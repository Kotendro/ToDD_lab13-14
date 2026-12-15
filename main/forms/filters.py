__all__ = [
    "DocumentFilterForm",
]

import re
from datetime import datetime, time, timedelta

from django import forms
from django.utils import timezone

from main.common.input_rules import apply_input_rule, get_input_rule
from main.db.repository import to_object_id
from main.documents.fields import (
    BOOLEAN,
    CHOICE,
    DATE,
    DATETIME,
    FLOAT,
    MONEY,
    INTEGER,
    REFERENCE,
)


class DocumentFilterForm(forms.Form):
    """
    Динамическая форма фильтрации по полям документа.

    Как фильтруется каждый тип поля:
        - text           -> вхождение без учёта регистра ($regex);
        - choice, ref    -> select, точное совпадение;
        - bool           -> select Да/Нет;
        - int, float, money -> диапазон "от" / "до" ($gte / $lte);
        - date, datetime -> диапазон дат включительно.

    reference_choices - варианты для полей-ссылок: {путь поля: [(id, подпись)]}.

    Ограничения ввода (только буквы, только цифры и т.д.) берутся
    из main/common/input_rules.py по document_type и пути поля -
    те же, что и у форм создания/редактирования.
    Если "от" больше "до", у поля "до" появляется ошибка.

    get_query() возвращает готовый фильтр для collection.find(),
    self.groups - поля, сгруппированные для шаблона, как в БД 11-12.
    """

    def __init__(
        self,
        *args,
        document_fields,
        document_type=None,
        reference_choices=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.document_fields = document_fields
        reference_choices = reference_choices or {}
        self.groups = []
        self.ranges = []

        for document_field in document_fields:
            names = self.add_filter_fields(
                document_field,
                reference_choices.get(document_field.path, []),
            )
            for name in names:
                form_field = self.fields[name]
                apply_input_rule(
                    form_field,
                    get_input_rule(document_type, document_field.path, form_field),
                )

            self.groups.append(
                {
                    "label": document_field.label,
                    "fields": [self[name] for name in names],
                }
            )

    def clean(self):
        cleaned_data = super().clean()
        for start_name, end_name in self.ranges:
            start = cleaned_data.get(start_name)
            end = cleaned_data.get(end_name)
            if start is not None and end is not None and start > end:
                self.add_error(end_name, "Значение «до» меньше значения «от».")
        return cleaned_data

    def add_filter_fields(self, document_field, reference_choices):
        """Добавить поля формы для одного поля документа, вернуть их имена."""
        name = document_field.name
        label = document_field.label
        kind = document_field.kind

        if kind == CHOICE:
            self.fields[name] = forms.ChoiceField(
                label=label,
                required=False,
                choices=[("", "Все"), *document_field.choices],
            )
            return [name]

        if kind == REFERENCE:
            self.fields[name] = forms.ChoiceField(
                label=label,
                required=False,
                choices=[("", "Все"), *reference_choices],
            )
            return [name]

        if kind == BOOLEAN:
            self.fields[name] = forms.NullBooleanField(
                label=label,
                required=False,
                widget=forms.Select(choices=[("", "Все"), ("true", "Да"), ("false", "Нет")]),
            )
            return [name]

        if kind in (DATE, DATETIME):
            return self.add_range_fields(
                name,
                label,
                forms.DateField,
                lambda attrs: forms.DateInput(attrs={**attrs, "type": "date"}, format="%Y-%m-%d"),
            )

        if kind in (FLOAT, MONEY):
            return self.add_range_fields(
                name,
                label,
                forms.FloatField,
                lambda attrs: forms.NumberInput(attrs={**attrs, "step": "any"}),
            )

        if kind == INTEGER:
            return self.add_range_fields(name, label, forms.IntegerField, forms.NumberInput)

        self.fields[name] = forms.CharField(label=label, required=False)
        return [name]

    def add_range_fields(self, name, label, field_class, make_widget):
        """Добавить пару полей "от" / "до", make_widget(attrs) создаёт виджет."""
        names = []
        for suffix, placeholder in (("gte", "от"), ("lte", "до")):
            range_name = f"{name}__{suffix}"
            self.fields[range_name] = field_class(
                label=f"{label} {placeholder}",
                required=False,
                widget=make_widget({"placeholder": placeholder}),
            )
            names.append(range_name)
        self.ranges.append(tuple(names))
        return names

    def get_values(self):
        """
        Заполненные и корректные значения фильтров.
        Кривое значение в одном поле не ломает остальные фильтры.
        """
        if not self.is_bound:
            return {}
        self.is_valid()
        return {
            name: value
            for name, value in self.cleaned_data.items()
            if value is not None and value != ""
        }

    def get_query(self):
        """Фильтр MongoDB по заполненным полям формы."""
        values = self.get_values()
        query = {}

        for document_field in self.document_fields:
            name = document_field.name
            path = document_field.path
            kind = document_field.kind
            condition = {}

            if kind in (DATE, DATETIME, FLOAT, MONEY, INTEGER):
                start = values.get(f"{name}__gte")
                end = values.get(f"{name}__lte")
                if kind in (DATE, DATETIME):
                    start = _day_start(start) if start else None
                    end = _day_start(end + timedelta(days=1)) if end else None
                    if start is not None:
                        condition["$gte"] = start
                    if end is not None:
                        condition["$lt"] = end
                else:
                    if start is not None:
                        condition["$gte"] = start
                    if end is not None:
                        condition["$lte"] = end
                if condition:
                    query[path] = condition
                continue

            if name not in values:
                continue
            value = values[name]

            if kind == REFERENCE:
                object_id = to_object_id(value)
                if object_id is not None:
                    query[path] = object_id
            elif kind in (CHOICE, BOOLEAN):
                query[path] = value
            else:
                query[path] = {"$regex": re.escape(value.strip()), "$options": "i"}

        return query

    def get_applied(self):
        """Применённые фильтры в виде [(подпись, значение)] - для шапки отчёта."""
        values = self.get_values()
        applied = []
        for name, value in values.items():
            field = self.fields[name]
            if isinstance(field, forms.ChoiceField):
                value = dict(field.choices).get(value, value)
            elif isinstance(field, forms.NullBooleanField):
                value = "Да" if value else "Нет"
            elif hasattr(value, "strftime"):
                value = value.strftime("%d.%m.%Y")
            applied.append((field.label, str(value)))
        return applied

    @property
    def is_active(self):
        return bool(self.get_values())


def _day_start(day):
    """Начало суток в текущем часовом поясе (для сравнения с датами в MongoDB)."""
    return timezone.make_aware(datetime.combine(day, time.min))
