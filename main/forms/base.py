__all__ = [
    "DocumentForm",
    "date_to_datetime",
    "datetime_to_date",
]

from datetime import date, datetime, time, timezone

from django import forms

from main.common.input_rules import apply_input_rule, get_input_rule


def date_to_datetime(value):
    """MongoDB не хранит отдельный тип "дата", поэтому дата сохраняется как полночь UTC."""
    if value is None:
        return None
    return datetime.combine(value, time.min, tzinfo=timezone.utc)


def datetime_to_date(value):
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).date()
    if isinstance(value, date):
        return value
    return None


class DocumentForm(forms.Form):
    """
    Общая форма документа MongoDB.

    Наследник описывает поля формы, группы полей (fieldsets) для шаблона
    и два преобразования:
        - document_to_initial(document) - документ -> начальные значения формы;
        - to_document() - cleaned_data -> документ для записи в коллекцию.

    pk редактируемого документа передаётся в форму, чтобы проверки
    уникальности не находили сам этот документ.

    reference_fields - поля-ссылки на другие документы:
    {имя поля формы: url_name списка, где этот документ выбирается}.

    Ограничения ввода берутся из main/common/input_rules.py по типу
    документа (document_type) и пути поля в документе (get_field_path) -
    те же, что и у фильтров списка.
    """

    document_type = None
    fieldsets = []
    reference_fields = {}

    def __init__(self, *args, pk=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.pk = pk
        self.setup_fields()
        for name, form_field in self.fields.items():
            apply_input_rule(
                form_field,
                get_input_rule(self.document_type, self.get_field_path(name), form_field),
            )

    def setup_fields(self):
        """Добавить поля, которые нельзя описать на уровне класса."""

    def get_field_path(self, name):
        """Путь к значению поля формы внутри документа."""
        return name

    @classmethod
    def document_to_initial(cls, document):
        raise NotImplementedError

    def to_document(self):
        raise NotImplementedError

    def get_fieldsets(self):
        """Группы полей для шаблона: [{"title": ..., "fields": [BoundField, ...]}]."""
        return [
            {"title": title, "fields": [self[name] for name in names]}
            for title, names in self.fieldsets
        ]
