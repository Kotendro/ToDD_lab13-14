__all__ = [
    "STATUS_CHOICES",
    "PARCEL_LIST_FIELDS",
    "PARCEL_FILTER_FIELDS",
    "PARCEL_REPORT_FIELDS",
]

from .fields import (
    CHOICE,
    DATETIME,
    FLOAT,
    REFERENCE,
    DocumentField,
    get_path,
    person_short_name,
)

STATUS_CHOICES = (
    ("accepted", "Принята"),
    ("in_transit", "В пути"),
    ("delivered", "Доставлена"),
    ("returned", "Возвращена"),
)


def _courier_short_name(document):
    full_name = (document.get("courier") or {}).get("full_name")
    if not full_name:
        return None
    last_name, *names = full_name.split()
    return person_short_name(
        {
            "last_name": last_name,
            "first_name": names[0] if names else None,
            "middle_name": names[1] if len(names) > 1 else None,
        }
    )


def _dimensions(document):
    size = document.get("dimensions") or {}
    if not size:
        return None
    return f"{size.get('length_cm')}×{size.get('width_cm')}×{size.get('height_cm')}"


PARCEL_LIST_FIELDS = [
    DocumentField("tracking_number", "Трек-номер"),
    DocumentField(
        "sender.last_name",
        "Отправитель",
        display=lambda doc: person_short_name(doc.get("sender")),
    ),
    DocumentField("sender.address.city", "Откуда"),
    DocumentField(
        "recipient.last_name",
        "Получатель",
        display=lambda doc: person_short_name(doc.get("recipient")),
    ),
    DocumentField("recipient.address.city", "Куда"),
    DocumentField("weight_kg", "Масса, кг", FLOAT),
    DocumentField("courier.full_name", "Курьер", display=_courier_short_name),
    DocumentField("status", "Статус", CHOICE, STATUS_CHOICES),
    DocumentField("sent_at", "Отправлена", DATETIME),
    DocumentField("received_at", "Получена", DATETIME),
]

PARCEL_FILTER_FIELDS = [
    DocumentField("tracking_number", "Трек-номер"),
    DocumentField("sender.last_name", "Фамилия отправителя"),
    DocumentField("sender.address.city", "Город отправления"),
    DocumentField("recipient.last_name", "Фамилия получателя"),
    DocumentField("recipient.address.city", "Город получения"),
    DocumentField("weight_kg", "Масса, кг", FLOAT),
    DocumentField("courier.id", "Курьер", REFERENCE),
    DocumentField("status", "Статус", CHOICE, STATUS_CHOICES),
    DocumentField("sent_at", "Дата отправления", DATETIME),
    DocumentField("received_at", "Дата получения", DATETIME),
]

PARCEL_REPORT_FIELDS = [
    DocumentField("tracking_number", "Трек-номер"),
    DocumentField(
        "sender.last_name",
        "Отправитель",
        display=lambda doc: person_short_name(doc.get("sender")),
    ),
    DocumentField(
        "sender.address.city",
        "Маршрут",
        display=lambda doc: (
            f"{get_path(doc, 'sender.address.city')} – {get_path(doc, 'recipient.address.city')}"
        ),
    ),
    DocumentField(
        "recipient.last_name",
        "Получатель",
        display=lambda doc: person_short_name(doc.get("recipient")),
    ),
    DocumentField("weight_kg", "Масса, кг", FLOAT),
    DocumentField("dimensions.length_cm", "Габариты, см", display=_dimensions),
    DocumentField("courier.full_name", "Курьер"),
    DocumentField("status", "Статус", CHOICE, STATUS_CHOICES),
    DocumentField("sent_at", "Отправлена", DATETIME),
    DocumentField("received_at", "Получена", DATETIME),
]
