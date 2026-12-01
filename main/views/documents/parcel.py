from main.db import CourierRepository, ParcelRepository
from main.documents import PARCEL_FILTER_FIELDS, PARCEL_LIST_FIELDS
from main.forms import ParcelForm
from main.views.common import (
    BaseDocumentCreateView,
    BaseDocumentDeleteView,
    BaseDocumentListView,
    BaseDocumentUpdateView,
)


class ParcelMixin:
    repository_class = ParcelRepository
    url_name = "parcel"
    title = "Посылка"
    title_plural = "Посылки"
    created_message = "Посылка добавлена."
    deleted_message = "Посылка удалена."
    not_found_message = "Посылка не найдена."


class ParcelListView(ParcelMixin, BaseDocumentListView):
    list_fields = PARCEL_LIST_FIELDS
    filter_fields = PARCEL_FILTER_FIELDS

    def get_reference_choices(self):
        return {"courier.id": CourierRepository().choices()}


class ParcelCreateView(ParcelMixin, BaseDocumentCreateView):
    form_class = ParcelForm


class ParcelUpdateView(ParcelMixin, BaseDocumentUpdateView):
    form_class = ParcelForm

    def get_document_title(self, document):
        return f"посылка {document['tracking_number']}"


class ParcelDeleteView(ParcelMixin, BaseDocumentDeleteView):
    pass
