__all__ = [
    "DocumentMixin",
    "ReturnUrlMixin",
]

from django.http import Http404
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme


class DocumentMixin:
    """
    Миксин - вьюха работает с одним типом документов.

    repository_class - репозиторий коллекции, url_name - префикс
    имён маршрутов (parcel -> main:parcel_list, main:parcel_edit ...),
    title / title_plural - названия типа документа для заголовков,
    *_message - сообщения после операций.
    """

    repository_class = None
    url_name = None
    title = None
    title_plural = None
    created_message = "Документ добавлен."
    deleted_message = "Документ удалён."
    not_found_message = "Документ не найден."

    def get_repository(self):
        if not hasattr(self, "_repository"):
            self._repository = self.repository_class()
        return self._repository

    def get_document(self):
        """Документ по pk из адреса или 404."""
        if not hasattr(self, "_document"):
            self._document = self.get_repository().get(self.kwargs["pk"])
            if self._document is None:
                raise Http404(self.not_found_message)
        return self._document

    def get_list_url(self):
        return reverse(f"main:{self.url_name}_list")


class ReturnUrlMixin:
    """
    Миксин - адрес возврата на list после операции.
    Адрес берётся из параметра next (GET или POST), чтобы пользователь
    вернулся на ту же страницу со всеми query (page, сортировка, фильтры).
    """

    return_url_param = "next"

    def get_return_url(self):
        """
        Адрес из next, если он безопасный (только наш хост),
        иначе - list документов без query.
        """
        url = self.request.POST.get(self.return_url_param) or self.request.GET.get(
            self.return_url_param
        )
        is_safe = url and url_has_allowed_host_and_scheme(
            url,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        )
        return url if is_safe else self.get_list_url()
