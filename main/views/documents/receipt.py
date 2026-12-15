from main.db import ParcelRepository, ReceiptRepository
from main.documents import RECEIPT_FILTER_FIELDS, RECEIPT_LIST_FIELDS
from main.forms import ReceiptForm
from main.views.common import (
    BaseDocumentCreateView,
    BaseDocumentDeleteView,
    BaseDocumentListView,
    BaseDocumentUpdateView,
)


class ReceiptMixin:
    repository_class = ReceiptRepository
    url_name = "receipt"
    title = "Товарный чек"
    title_plural = "Товарные чеки"
    created_message = "Чек добавлен."
    deleted_message = "Чек удалён."
    not_found_message = "Чек не найден."


class ReceiptListView(ReceiptMixin, BaseDocumentListView):
    list_fields = RECEIPT_LIST_FIELDS
    filter_fields = RECEIPT_FILTER_FIELDS
    based_on = [("Посылка", "parcel", "receipt")]


class ReceiptCreateView(ReceiptMixin, BaseDocumentCreateView):
    form_class = ReceiptForm


class ReceiptUpdateView(ReceiptMixin, BaseDocumentUpdateView):
    form_class = ReceiptForm

    def get_document_title(self, document):
        return f"чек {document['receipt_number']}"

    def after_save(self, pk, document):
        ParcelRepository().update_receipt_snapshot(pk, document)


class ReceiptDeleteView(ReceiptMixin, BaseDocumentDeleteView):
    def get_delete_error(self, document):
        parcel = ParcelRepository().get_by_receipt(document["_id"])
        if parcel:
            return (
                "Невозможно удалить чек: по нему оформлена посылка "
                f"{parcel['tracking_number']}. Сначала удалите посылку."
            )
        return None
