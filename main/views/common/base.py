__all__ = [
    "BaseDocumentListView",
    "BaseDocumentCreateView",
    "BaseDocumentUpdateView",
    "BaseDocumentDeleteView",
]

from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.urls import reverse
from django.views import View
from django.views.generic import FormView, TemplateView
from pymongo import ASCENDING, DESCENDING

from main.forms import DocumentFilterForm

from .mixins import DocumentMixin, ReturnUrlMixin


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


class BaseDocumentFormView(DocumentMixin, ReturnUrlMixin, FormView):
    template_name = "main/common/form.html"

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

    def get_initial(self):
        initial = super().get_initial()
        for name in self.form_class.base_fields:
            if name in self.request.GET:
                initial[name] = self.request.GET[name]
        return initial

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

    def get_initial(self):
        return self.form_class.document_to_initial(self.get_document())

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
