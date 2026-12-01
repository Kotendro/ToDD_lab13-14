__all__ = [
    "TRANSPORT_CHOICES",
    "COURIER_LIST_FIELDS",
    "COURIER_FILTER_FIELDS",
    "COURIER_REPORT_FIELDS",
]

from .fields import BOOLEAN, CHOICE, DATE, TEXT, DocumentField

TRANSPORT_CHOICES = (
    ("foot", "Пешком"),
    ("bike", "Велосипед"),
    ("car", "Легковой автомобиль"),
    ("van", "Фургон"),
)

COURIER_LIST_FIELDS = [
    DocumentField("last_name", "Фамилия"),
    DocumentField("first_name", "Имя"),
    DocumentField("middle_name", "Отчество"),
    DocumentField("phone", "Телефон"),
    DocumentField("transport", "Транспорт", CHOICE, TRANSPORT_CHOICES),
    DocumentField("hired_at", "Дата приёма", DATE),
    DocumentField("is_active", "Работает", BOOLEAN),
]

COURIER_FILTER_FIELDS = COURIER_LIST_FIELDS

COURIER_REPORT_FIELDS = [
    DocumentField(
        "last_name",
        "ФИО",
        TEXT,
        display=lambda doc: " ".join(
            part for part in (doc.get("last_name"), doc.get("first_name"), doc.get("middle_name")) if part
        ),
    ),
    DocumentField("phone", "Телефон"),
    DocumentField("transport", "Транспорт", CHOICE, TRANSPORT_CHOICES),
    DocumentField("hired_at", "Дата приёма", DATE),
    DocumentField("is_active", "Работает", BOOLEAN),
]
