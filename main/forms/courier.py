__all__ = [
    "CourierForm",
]

from django import forms
from django.utils import timezone

from main.db import CourierRepository
from main.documents import TRANSPORT_CHOICES

from .base import DocumentForm, date_to_datetime, datetime_to_date
from .validators import normalize_phone


class CourierForm(DocumentForm):
    document_type = "courier"

    last_name = forms.CharField(label="Фамилия", max_length=60)
    first_name = forms.CharField(label="Имя", max_length=60)
    middle_name = forms.CharField(label="Отчество", max_length=60, required=False)
    phone = forms.CharField(label="Телефон", max_length=25)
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

    def clean_hired_at(self):
        hired_at = self.cleaned_data["hired_at"]
        if hired_at > timezone.localdate():
            raise forms.ValidationError("Дата приёма не может быть в будущем.")
        return hired_at

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if not 10 <= len(phone.lstrip("+")) <= 15:
            raise forms.ValidationError("В номере телефона должно быть от 10 до 15 цифр.")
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
