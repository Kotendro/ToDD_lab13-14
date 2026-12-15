__all__ = [
    "DocumentField",
    "format_money",
    "get_path",
    "format_value",
    "person_short_name",
]

from dataclasses import dataclass, field
from datetime import date, datetime

from django.utils import timezone

TEXT = "text"
INTEGER = "int"
FLOAT = "float"
MONEY = "money"
DATE = "date"
DATETIME = "datetime"
CHOICE = "choice"
BOOLEAN = "bool"
REFERENCE = "ref"


def get_path(document, path):
    """Значение по пути через точку: get_path(doc, "sender.address.city")."""
    value = document
    for key in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def person_short_name(person):
    """Фамилия И. О. из вложенного документа с ФИО."""
    if not person:
        return None
    initials = "".join(
        f"{person[key][0]}." for key in ("first_name", "middle_name") if person.get(key)
    )
    return f"{person.get('last_name', '')} {initials}".strip()


def format_money(value):
    """Сумма с разделением разрядов: 54990.5 -> "54 990,50"."""
    integer, fraction = f"{float(value or 0):.2f}".split(".")
    groups = []
    while len(integer) > 3:
        groups.insert(0, integer[-3:])
        integer = integer[:-3]
    groups.insert(0, integer)
    return f"{' '.join(groups)},{fraction}"


def format_value(value, kind=TEXT, choices=()):
    """Значение поля документа в виде строки для таблицы и PDF."""
    if value is None or value == "":
        return "—"
    if kind == CHOICE:
        return dict(choices).get(value, value)
    if kind == BOOLEAN:
        return "Да" if value else "Нет"
    if kind == DATETIME and isinstance(value, datetime):
        return timezone.localtime(value).strftime("%d.%m.%Y %H:%M")
    if kind == DATE and isinstance(value, (date, datetime)):
        return value.strftime("%d.%m.%Y")
    if kind == MONEY:
        return format_money(value)
    if kind == FLOAT:
        return f"{value:.2f}".replace(".", ",")
    return str(value)


@dataclass(frozen=True)
class DocumentField:
    """
    Описание поля документа для таблицы, сортировки и фильтров.

    path      - путь к значению в документе через точку;
    kind      - тип значения (text, int, float, date, datetime, choice, bool, ref);
    display   - своя функция отображения (document -> str), если путь
                указывает не на то, что надо показать (например, ФИО);
    sortable  - можно ли сортировать таблицу по этому полю.
    """

    path: str
    label: str
    kind: str = TEXT
    choices: tuple = field(default_factory=tuple)
    display: object = None
    sortable: bool = True

    @property
    def name(self):
        return self.path.replace(".", "__")

    def render(self, document):
        if self.display is not None:
            value = self.display(document)
            return "—" if value in (None, "") else value
        return format_value(get_path(document, self.path), self.kind, self.choices)
