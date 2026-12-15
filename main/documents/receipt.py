__all__ = [
    "RECEIPT_LIST_FIELDS",
    "RECEIPT_FILTER_FIELDS",
    "RECEIPT_REPORT_FIELDS",
    "receipt_items_label",
]

from .fields import DATETIME, MONEY, DocumentField, person_short_name


def receipt_items_label(document):
    """Первый товар чека и сколько ещё: "Шкаф-купе «Комфорт» и ещё 2"."""
    items = document.get("items") or []
    if not items:
        return None
    label = items[0].get("name", "")
    return f"{label} и ещё {len(items) - 1}" if len(items) > 1 else label


def _items_count(document):
    return str(sum(item.get("quantity") or 0 for item in document.get("items") or []))


RECEIPT_LIST_FIELDS = [
    DocumentField("receipt_number", "Номер чека"),
    DocumentField("purchased_at", "Дата покупки", DATETIME),
    DocumentField("store.name", "Магазин"),
    DocumentField(
        "customer.last_name",
        "Покупатель",
        display=lambda doc: person_short_name(doc.get("customer")),
    ),
    DocumentField("customer.address.city", "Город"),
    DocumentField("items.name", "Товары", display=receipt_items_label, sortable=False),
    DocumentField("total", "Сумма, ₽", MONEY),
]

RECEIPT_FILTER_FIELDS = [
    DocumentField("receipt_number", "Номер чека"),
    DocumentField("purchased_at", "Дата покупки", DATETIME),
    DocumentField("store.name", "Магазин"),
    DocumentField("customer.last_name", "Фамилия покупателя"),
    DocumentField("customer.phone", "Телефон покупателя"),
    DocumentField("customer.address.city", "Город покупателя"),
    DocumentField("items.name", "Товар в чеке"),
    DocumentField("total", "Сумма, ₽", MONEY),
]

RECEIPT_REPORT_FIELDS = [
    DocumentField("receipt_number", "Номер чека"),
    DocumentField("purchased_at", "Дата покупки", DATETIME),
    DocumentField("store.name", "Магазин"),
    DocumentField(
        "customer.last_name",
        "Покупатель",
        display=lambda doc: person_short_name(doc.get("customer")),
    ),
    DocumentField("customer.address.city", "Город"),
    DocumentField("items.name", "Товары", display=receipt_items_label),
    DocumentField("items.quantity", "Шт.", display=_items_count),
    DocumentField("total", "Сумма, ₽", MONEY),
]
