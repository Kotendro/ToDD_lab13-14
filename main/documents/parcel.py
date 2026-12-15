__all__ = [
    "STATUS_CHOICES",
    "TRANSPORT_CHOICES",
    "PARCEL_LIST_FIELDS",
    "PARCEL_FILTER_FIELDS",
    "PARCEL_REPORT_FIELDS",
]

from .fields import (
    CHOICE,
    DATETIME,
    FLOAT,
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

TRANSPORT_CHOICES = (
    ("foot", "Пешком"),
    ("bike", "Велосипед"),
    ("car", "Легковой автомобиль"),
    ("van", "Фургон"),
)


def _dimensions(document):
    size = document.get("dimensions") or {}
    if not size:
        return None
    return f"{size.get('length_cm')}×{size.get('width_cm')}×{size.get('height_cm')}"


def _route(document):
    return (
        f"{get_path(document, 'sender.address.city')} – "
        f"{get_path(document, 'recipient.address.city')}"
    )


PARCEL_LIST_FIELDS = [
    DocumentField("tracking_number", "Трек-номер"),
    DocumentField("receipt.number", "Чек"),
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
    DocumentField(
        "courier.last_name",
        "Курьер",
        display=lambda doc: person_short_name(doc.get("courier")),
    ),
    DocumentField("status", "Статус", CHOICE, STATUS_CHOICES),
    DocumentField("sent_at", "Отправлена", DATETIME),
    DocumentField("received_at", "Получена", DATETIME),
]

PARCEL_FILTER_FIELDS = [
    DocumentField("tracking_number", "Трек-номер"),
    DocumentField("receipt.number", "Номер чека"),
    DocumentField("sender.last_name", "Фамилия отправителя"),
    DocumentField("sender.address.city", "Город отправления"),
    DocumentField("recipient.last_name", "Фамилия получателя"),
    DocumentField("recipient.address.city", "Город получения"),
    DocumentField("weight_kg", "Масса, кг", FLOAT),
    DocumentField("courier.last_name", "Фамилия курьера"),
    DocumentField("courier.transport", "Транспорт курьера", CHOICE, TRANSPORT_CHOICES),
    DocumentField("status", "Статус", CHOICE, STATUS_CHOICES),
    DocumentField("sent_at", "Дата отправления", DATETIME),
    DocumentField("received_at", "Дата получения", DATETIME),
]

PARCEL_REPORT_FIELDS = [
    DocumentField("tracking_number", "Трек-номер"),
    DocumentField("receipt.number", "Чек"),
    DocumentField(
        "recipient.last_name",
        "Получатель",
        display=lambda doc: person_short_name(doc.get("recipient")),
    ),
    DocumentField("sender.address.city", "Маршрут", display=_route),
    DocumentField("weight_kg", "Масса, кг", FLOAT),
    DocumentField("dimensions.length_cm", "Габариты, см", display=_dimensions),
    DocumentField(
        "courier.last_name",
        "Курьер",
        display=lambda doc: person_short_name(doc.get("courier")),
    ),
    DocumentField("status", "Статус", CHOICE, STATUS_CHOICES),
    DocumentField("sent_at", "Отправлена", DATETIME),
    DocumentField("received_at", "Получена", DATETIME),
]
