from main.db import CourierRepository, ParcelRepository
from main.db.repository import courier_full_name
from main.documents import COURIER_FILTER_FIELDS, COURIER_LIST_FIELDS
from main.forms import CourierForm
from main.views.common import (
    BaseDocumentCreateView,
    BaseDocumentDeleteView,
    BaseDocumentListView,
    BaseDocumentUpdateView,
)


class CourierMixin:
    repository_class = CourierRepository
    url_name = "courier"
    title = "Курьер"
    title_plural = "Курьеры"
    created_message = "Курьер добавлен."
    deleted_message = "Курьер удалён."
    not_found_message = "Курьер не найден."


class CourierListView(CourierMixin, BaseDocumentListView):
    list_fields = COURIER_LIST_FIELDS
    filter_fields = COURIER_FILTER_FIELDS
    based_on = [("Посылка", "parcel", "courier")]


class CourierCreateView(CourierMixin, BaseDocumentCreateView):
    form_class = CourierForm


class CourierUpdateView(CourierMixin, BaseDocumentUpdateView):
    form_class = CourierForm

    def get_document_title(self, document):
        return f"курьер {courier_full_name(document)}"

    def after_save(self, pk, document):
        ParcelRepository().update_courier_snapshot(pk, document)


class CourierDeleteView(CourierMixin, BaseDocumentDeleteView):
    def get_delete_error(self, document):
        count = ParcelRepository().count_by_courier(document["_id"])
        if count:
            return (
                f"Невозможно удалить курьера: за ним числится посылок - {count}. "
                "Переназначьте или удалите эти посылки."
            )
        return None
