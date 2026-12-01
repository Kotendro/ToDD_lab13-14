__all__ = [
    "CourierForm",
]

from django import forms

from main.db import CourierRepository
from main.documents import TRANSPORT_CHOICES

from .base import DocumentForm, date_to_datetime, datetime_to_date
from .validators import letters_validator, normalize_phone, phone_validator


class CourierForm(DocumentForm):
    last_name = forms.CharField(label="Фамилия", max_length=60, validators=[letters_validator])
    first_name = forms.CharField(label="Имя", max_length=60, validators=[letters_validator])
    middle_name = forms.CharField(
        label="Отчество", max_length=60, required=False, validators=[letters_validator]
    )
    phone = forms.CharField(
        label="Телефон",
        max_length=25,
        validators=[phone_validator],
        widget=forms.TextInput(attrs={"inputmode": "tel"}),
    )
    transport = forms.ChoiceField(label="Транспорт", choices=TRANSPORT_CHOICES)
    hired_at = forms.DateField(
        label="Дата приёма на работу",
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    is_active = forms.BooleanField(label="Работает", required=False, initial=True)

    fieldsets = [
        ("Курьер", ["last_name", "first_name", "middle_name", "phone"]),
        ("Работа", ["transport", "hired_at", "is_active"]),
    ]

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if CourierRepository().exists({"phone": phone}, exclude_pk=self.pk):
            raise forms.ValidationError("Курьер с таким телефоном уже есть.")
        return phone

    @classmethod
    def document_to_initial(cls, document):
        return {
            "last_name": document.get("last_name"),
            "first_name": document.get("first_name"),
            "middle_name": document.get("middle_name"),
            "phone": document.get("phone"),
            "transport": document.get("transport"),
            "hired_at": datetime_to_date(document.get("hired_at")),
            "is_active": document.get("is_active", False),
        }

    def to_document(self):
        data = self.cleaned_data
        return {
            "last_name": data["last_name"],
            "first_name": data["first_name"],
            "middle_name": data["middle_name"] or None,
            "phone": data["phone"],
            "transport": data["transport"],
            "hired_at": date_to_datetime(data["hired_at"]),
            "is_active": data["is_active"],
        }
