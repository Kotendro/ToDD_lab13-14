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
    return timezone.make_aware(datetime.combine(day, time.min))
