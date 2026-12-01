__all__ = [
    "DocumentForm",
    "date_to_datetime",
    "datetime_to_date",
]

from datetime import date, datetime, time, timezone

from django import forms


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
    """

    fieldsets = []

    def __init__(self, *args, pk=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.pk = pk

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
