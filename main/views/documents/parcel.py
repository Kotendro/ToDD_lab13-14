from main.db import ParcelRepository, ReceiptRepository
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


class ParcelFormMixin:
    """
    Когда в форме посылки выбран чек (через список или "Оформить доставку"),
    из чека берутся получатель (покупатель), адрес отправителя (магазин),
    масса и габариты. Курьер, трек-номер и паспортные данные не меняются.
    """

    form_class = ParcelForm

    def fill_from_receipt(self, initial, receipt_id):
        receipt = ReceiptRepository().get(receipt_id)
        if receipt is not None:
            initial.update(ParcelForm.initial_from_receipt(receipt))

    def after_pick(self, initial, field_name, picked):
        if field_name == "receipt":
            self.fill_from_receipt(initial, picked)


class ParcelListView(ParcelMixin, BaseDocumentListView):
    list_fields = PARCEL_LIST_FIELDS
    filter_fields = PARCEL_FILTER_FIELDS


class ParcelCreateView(ParcelMixin, ParcelFormMixin, BaseDocumentCreateView):
    def get_base_initial(self):
        initial = super().get_base_initial()
        if initial.get("receipt"):
            self.fill_from_receipt(initial, initial["receipt"])
        return initial


class ParcelUpdateView(ParcelMixin, ParcelFormMixin, BaseDocumentUpdateView):
    def get_document_title(self, document):
        return f"посылка {document['tracking_number']}"


class ParcelDeleteView(ParcelMixin, BaseDocumentDeleteView):
    pass
