__all__ = [
    "BaseDocumentListView",
    "BaseDocumentCreateView",
    "BaseDocumentUpdateView",
    "BaseDocumentDeleteView",
]

from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.urls import reverse
from django.views import View
from django.views.generic import FormView, TemplateView
from pymongo import ASCENDING, DESCENDING

from main.common.widgets import PICK_PARAM
from main.db.drafts import FormDraftRepository
from main.forms import DocumentFilterForm

from .mixins import DocumentMixin, ReturnUrlMixin

DRAFT_PARAM = "draft"
PICKED_PARAM = "picked"


def add_query(url, **params):
    """Дописать параметры к адресу, в котором уже может быть query."""
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}{urlencode(params)}"


class BaseDocumentListView(DocumentMixin, TemplateView):
    """
    Вьюха - Общий шаблон для странички list.
    Поддерживает сортировку, фильтрацию, пагинацию
    и кнопку "создать на основании".

    list_fields   - колонки таблицы (DocumentField);
    filter_fields - поля блока фильтров;
    based_on      - варианты "создать на основании":
                    [(название, url_name документа, имя параметра)].
    """

    template_name = "main/common/list.html"
    paginate_by = 20
    page_kwarg = "page"
    list_fields = []
    filter_fields = []
    based_on = []
    return_url_param = ReturnUrlMixin.return_url_param

    def get_reference_choices(self):
        """Варианты для полей-ссылок в фильтрах: {путь: [(id, подпись)]}."""
        return {}

    def get_filter_form(self):
        """Форма фильтров по текущим GET-параметрам (создаётся один раз)."""
        if not hasattr(self, "_filter_form"):
            self._filter_form = DocumentFilterForm(
                self.request.GET,
                document_fields=self.filter_fields,
                document_type=self.url_name,
                reference_choices=self.get_reference_choices(),
            )
        return self._filter_form

    def get_sort(self):
        """Сортировка из query: sort_by - имя колонки, sort_order - asc/desc."""
        sort_by = self.request.GET.get("sort_by")
        sort_order = self.request.GET.get("sort_order", "asc")
        direction = DESCENDING if sort_order == "desc" else ASCENDING

        for field in self.list_fields:
            if field.sortable and field.name == sort_by:
                return [(field.path, direction), ("_id", DESCENDING)]
        return [("_id", DESCENDING)]

    def get_paginator(self):
        if not hasattr(self, "_paginator"):
            documents = self.get_repository().find(
                self.get_filter_form().get_query(),
                self.get_sort(),
            )
            self._paginator = Paginator(documents, self.paginate_by)
        return self._paginator

    def get_valid_page_url(self):
        """
        Если page из query больше не существует (например, удалили
        последний документ на последней странице или сузили фильтр),
        вернуть адрес ближайшей валидной страницы с теми же query.
        Если page валидна - вернуть None.
        """
        page = self.request.GET.get(self.page_kwarg)
        if page is None:
            return None

        paginator = self.get_paginator()
        try:
            number = int(page)
        except ValueError:
            number = paginator.num_pages if page == "last" else 1

        valid_number = min(max(number, 1), paginator.num_pages)
        if str(valid_number) == page:
            return None

        query = self.request.GET.copy()
        if valid_number == 1:
            query.pop(self.page_kwarg)
        else:
            query[self.page_kwarg] = str(valid_number)
        return f"{self.request.path}?{query.urlencode()}"

    def get(self, request, *args, **kwargs):
        valid_page_url = self.get_valid_page_url()
        if valid_page_url:
            return redirect(valid_page_url)
        return super().get(request, *args, **kwargs)

    def with_return_url(self, url, **params):
        """Добавить к url параметр next с текущим адресом list и доп. параметры."""
        params[self.return_url_param] = self.request.get_full_path()
        return f"{url}?{urlencode(params)}"

    def get_headers(self):
        """Заголовки колонок с информацией о сортировке."""
        sort_by = self.request.GET.get("sort_by")
        sort_order = self.request.GET.get("sort_order", "asc")
        headers = []

        for field in self.list_fields:
            header = {"display_name": field.label, "sortable": field.sortable}
            if field.sortable:
                is_sorted = sort_by == field.name
                header["field_name"] = field.name
                header["is_sorted"] = is_sorted
                header["sort_order"] = sort_order if is_sorted else None
                header["next_sort_order"] = "desc" if is_sorted and sort_order == "asc" else "asc"
            headers.append(header)
        return headers

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        page_obj = self.get_paginator().get_page(self.request.GET.get(self.page_kwarg))

        context["title"] = self.title_plural
        context["headers"] = self.get_headers()
        context["page_obj"] = page_obj
        context["is_paginated"] = page_obj.has_other_pages()
        context["filter_form"] = self.get_filter_form()
        context["create_url"] = self.with_return_url(reverse(f"main:{self.url_name}_create"))
        context["return_url"] = self.request.get_full_path()
        context["return_url_param"] = self.return_url_param
        context["based_on_options"] = [
            {
                "title": title,
                "create_url": reverse(f"main:{url_name}_create"),
                "field_name": param,
            }
            for title, url_name, param in self.based_on
        ]
        context["pick"] = self.get_pick_context()
        context["rows"] = [
            {
                "pk": str(document["_id"]),
                "values": [field.render(document) for field in self.list_fields],
                "edit_url": self.with_return_url(
                    reverse(f"main:{self.url_name}_edit", args=[document["_id"]])
                ),
                "delete_url": self.with_return_url(
                    reverse(f"main:{self.url_name}_delete", args=[document["_id"]])
                ),
            }
            for document in page_obj.object_list
        ]
        return context

    def get_pick_context(self):
        """
        Режим выбора документа для формы (?pick=<ключ черновика>):
        вместо кнопок создания/изменения - "Выбрать" и "Отмена".
        "Выбрать" возвращает на форму с параметрами draft и picked=<id>.
        """
        key = self.request.GET.get(PICK_PARAM)
        draft = FormDraftRepository().get(key)
        if draft is None:
            return None

        return_url = add_query(draft["return_url"], **{DRAFT_PARAM: key})
        return {
            "form_title": draft["form_title"],
            "field_title": draft["field_title"],
            "select_url": f"{return_url}&{PICKED_PARAM}=",
            "cancel_url": return_url,
        }


class BaseDocumentFormView(DocumentMixin, ReturnUrlMixin, FormView):
    """
    Общая логика форм создания и редактирования.

    Связанные документы (поля из form_class.reference_fields) выбираются
    не из выпадающего списка, а на странице списка: кнопка "Выбрать..."
    сохраняет введённое в черновик (коллекция form_drafts) и переводит
    на список, после выбора форма открывается снова с теми же данными
    и выбранным документом.
    """

    template_name = "main/common/form.html"

    def get_base_initial(self):
        """Начальные значения формы без учёта черновика."""
        return super().get_initial()

    def get_initial(self):
        """
        Если вернулись со страницы выбора (?draft=...&picked=...),
        восстановить введённые раньше значения и подставить выбранный документ.
        """
        initial = self.get_base_initial()
        draft = FormDraftRepository().pop(self.request.GET.get(DRAFT_PARAM))
        if draft is None:
            return initial

        for name, values in draft["data"].items():
            initial[name] = values if len(values) > 1 else values[0]
        for name, field in self.form_class.base_fields.items():
            if isinstance(field, forms.BooleanField) and name not in draft["data"]:
                initial[name] = False

        picked = self.request.GET.get(PICKED_PARAM)
        if picked:
            initial[draft["field_name"]] = picked
            self.after_pick(initial, draft["field_name"], picked)
        return initial

    def after_pick(self, initial, field_name, picked):
        """Дозаполнить форму после выбора связанного документа (по умолчанию ничего)."""

    def post(self, request, *args, **kwargs):
        field_name = request.POST.get(PICK_PARAM)
        if field_name:
            return self.start_pick(field_name)
        return super().post(request, *args, **kwargs)

    def start_pick(self, field_name):
        """
        Нажата кнопка "Выбрать..." у поля field_name: форма не проверяется
        и не сохраняется, введённое кладётся в черновик, а пользователь
        переходит на список связанных документов в режиме выбора.
        """
        url_name = self.form_class.reference_fields.get(field_name)
        if url_name is None:
            return redirect(self.request.get_full_path())

        data = self.request.POST.copy()
        for key in ("csrfmiddlewaretoken", PICK_PARAM):
            data.pop(key, None)

        key = FormDraftRepository().save(
            data=dict(data.lists()),
            field_name=field_name,
            return_url=self.get_form_url(),
            form_title=self.get_form_title(),
            field_title=str(self.form_class.base_fields[field_name].label),
        )
        return redirect(add_query(reverse(f"main:{url_name}_list"), **{PICK_PARAM: key}))

    def get_form_url(self):
        """Адрес формы без параметров черновика - сюда вернёмся после выбора."""
        query = self.request.GET.copy()
        for key in (DRAFT_PARAM, PICKED_PARAM):
            query.pop(key, None)
        query_string = query.urlencode()
        return f"{self.request.path}?{query_string}" if query_string else self.request.path

    def get_form_title(self):
        return self.title

    def get_success_url(self):
        return self.get_return_url()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cancel_url"] = self.get_return_url()
        return context

    def after_save(self, pk, document):
        """Действия после записи документа (например, обновить связанные документы)."""


class BaseDocumentCreateView(BaseDocumentFormView):
    """
    Вьюха - Общий шаблон для странички form при создании.
    Значения полей можно подставить через query, например
    ?courier=<id> - так работает "создать на основании".
    """

    def get_base_initial(self):
        initial = super().get_base_initial()
        for name in self.form_class.base_fields:
            if name in self.request.GET:
                initial[name] = self.request.GET[name]
        return initial

    def get_form_title(self):
        return f"Добавление: {self.title.lower()}"

    def form_valid(self, form):
        document = form.to_document()
        pk = self.get_repository().insert(document)
        self.after_save(pk, document)
        messages.success(self.request, self.created_message)
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = f"Добавление: {self.title.lower()}"
        return context


class BaseDocumentUpdateView(BaseDocumentFormView):
    """
    Вьюха - Общий шаблон для странички form при редактировании.
    """

    def get_base_initial(self):
        return self.form_class.document_to_initial(self.get_document())

    def get_form_title(self):
        return f"Редактирование: {self.get_document_title(self.get_document())}"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["pk"] = self.get_document()["_id"]
        return kwargs

    def form_valid(self, form):
        pk = self.get_document()["_id"]
        document = form.to_document()
        self.get_repository().update(pk, document)
        self.after_save(pk, document)
        messages.success(self.request, "Изменения сохранены.")
        return super().form_valid(form)

    def get_document_title(self, document):
        return str(document["_id"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = f"Редактирование: {self.get_document_title(self.get_document())}"
        return context


class BaseDocumentDeleteView(DocumentMixin, ReturnUrlMixin, View):
    """
    Вьюха - Общий шаблон для удаления.
    """

    http_method_names = ["post"]

    def get_delete_error(self, document):
        """Причина, по которой документ нельзя удалить, или None."""
        return None

    def post(self, request, *args, **kwargs):
        document = self.get_document()
        error = self.get_delete_error(document)
        if error:
            messages.error(request, error)
        else:
            self.get_repository().delete(document["_id"])
            messages.success(request, self.deleted_message)
        return redirect(self.get_return_url())
