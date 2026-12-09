__all__ = [
    "ParcelForm",
]

from decimal import Decimal

from django import forms
from django.utils import timezone

from main.db import CourierRepository, ParcelRepository
from main.common.widgets import RelatedPickerWidget
from main.db.repository import courier_full_name, courier_snapshot
from main.documents import STATUS_CHOICES

from .base import DocumentForm, date_to_datetime, datetime_to_date
from .validators import (
    passport_number_validator,
    passport_series_validator,
    postal_code_validator,
)

PERSONS = (
    ("sender", "Отправитель"),
    ("recipient", "Получатель"),
)

DATETIME_WIDGET = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")
DATETIME_FORMATS = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]


def person_form_fields():
    """
    Поля формы одного участника (отправителя или получателя):
    ФИО, адрес и паспортные данные. Ключ - путь внутри вложенного документа.
    """
    return {
        "last_name": forms.CharField(label="Фамилия", max_length=60),
        "first_name": forms.CharField(label="Имя", max_length=60),
        "middle_name": forms.CharField(label="Отчество", max_length=60, required=False),
        "address.city": forms.CharField(label="Город", max_length=80),
        "address.street": forms.CharField(label="Улица, дом, квартира", max_length=150),
        "address.postal_code": forms.CharField(
            label="Индекс",
            max_length=6,
            validators=[postal_code_validator],
        ),
        "passport.series": forms.CharField(
            label="Серия паспорта",
            max_length=4,
            validators=[passport_series_validator],
        ),
        "passport.number": forms.CharField(
            label="Номер паспорта",
            max_length=6,
            validators=[passport_number_validator],
        ),
        "passport.issued_by": forms.CharField(label="Кем выдан", max_length=150),
        "passport.issued_at": forms.DateField(
            label="Дата выдачи",
            widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        ),
    }


def form_name(prefix, path):
    return f"{prefix}_{path.replace('.', '_')}"


class ParcelForm(DocumentForm):
    """
    Форма посылки. Отправитель и получатель - вложенные документы
    с одинаковым набором полей, поэтому их поля создаются в setup_fields
    из person_form_fields() с префиксом sender_ / recipient_.
    """

    document_type = "parcel"
    reference_fields = {"courier": "courier"}

    tracking_number = forms.CharField(label="Трек-номер", max_length=20)
    weight_kg = forms.DecimalField(
        label="Масса, кг",
        min_value=Decimal("0.01"),
        max_value=Decimal("1000"),
        max_digits=6,
        decimal_places=2,
    )
    length_cm = forms.IntegerField(label="Длина, см", min_value=1, max_value=500)
    width_cm = forms.IntegerField(label="Ширина, см", min_value=1, max_value=500)
    height_cm = forms.IntegerField(label="Высота, см", min_value=1, max_value=500)
    courier = forms.CharField(label="Курьер", required=False)
    status = forms.ChoiceField(label="Статус", choices=STATUS_CHOICES)
    sent_at = forms.DateTimeField(
        label="Дата и время отправления",
        input_formats=DATETIME_FORMATS,
        widget=DATETIME_WIDGET,
    )
    received_at = forms.DateTimeField(
        label="Дата и время получения",
        required=False,
        input_formats=DATETIME_FORMATS,
        widget=DATETIME_WIDGET,
    )

    def setup_fields(self):
        self.fieldsets = [("Посылка", ["tracking_number", "status"])]
        self.field_paths = {}

        for prefix, title in PERSONS:
            names = []
            for path, field in person_form_fields().items():
                name = form_name(prefix, path)
                self.fields[name] = field
                self.field_paths[name] = f"{prefix}.{path}"
                names.append(name)
            self.fieldsets.append((title, names))

        self.fieldsets += [
            ("Масса и габариты", ["weight_kg", "length_cm", "width_cm", "height_cm"]),
            ("Курьер и даты", ["courier", "sent_at", "received_at"]),
        ]

        self.couriers = CourierRepository()
        self.fields["courier"].widget = RelatedPickerWidget(get_label=self.courier_label)

    def get_field_path(self, name):
        return self.field_paths.get(name, name)

    def courier_label(self, courier_id):
        courier = self.couriers.get(courier_id)
        return courier_full_name(courier) if courier else None

    def clean_courier(self):
        courier_id = self.cleaned_data["courier"]
        if courier_id and self.couriers.get(courier_id) is None:
            raise forms.ValidationError("Курьер не найден - выберите его заново.")
        return courier_id

    def clean_tracking_number(self):
        tracking_number = self.cleaned_data["tracking_number"].strip().upper()
        if ParcelRepository().exists({"tracking_number": tracking_number}, exclude_pk=self.pk):
            raise forms.ValidationError("Посылка с таким трек-номером уже есть.")
        return tracking_number

    def clean(self):
        """
        Проверки, которые зависят от нескольких полей или от текущего времени:
        даты не в будущем, получение не раньше отправления, статус согласован
        с датой получения, паспорт выдан до отправки посылки.
        """
        cleaned_data = super().clean()
        sent_at = cleaned_data.get("sent_at")
        received_at = cleaned_data.get("received_at")
        status = cleaned_data.get("status")
        now = timezone.now()

        if sent_at and sent_at > now:
            self.add_error("sent_at", "Дата отправления не может быть в будущем.")
        if received_at and received_at > now:
            self.add_error("received_at", "Дата получения не может быть в будущем.")

        for prefix, _ in PERSONS:
            name = form_name(prefix, "passport.issued_at")
            issued_at = cleaned_data.get(name)
            if issued_at and issued_at > timezone.localdate():
                self.add_error(name, "Дата выдачи паспорта не может быть в будущем.")
            elif issued_at and sent_at and issued_at > timezone.localtime(sent_at).date():
                self.add_error(name, "Паспорт выдан позже отправки посылки.")

        if sent_at and received_at and received_at < sent_at:
            self.add_error("received_at", "Посылка не может быть получена раньше отправления.")
        if status == "delivered" and not received_at:
            self.add_error("received_at", "Для доставленной посылки укажите дату получения.")
        if received_at and status in ("accepted", "in_transit"):
            self.add_error("status", "Если посылка получена, статус должен быть «Доставлена» или «Возвращена».")

        return cleaned_data

    @classmethod
    def document_to_initial(cls, document):
        initial = {
            "tracking_number": document.get("tracking_number"),
            "weight_kg": document.get("weight_kg"),
            "status": document.get("status"),
            "sent_at": document.get("sent_at"),
            "received_at": document.get("received_at"),
            "courier": str((document.get("courier") or {}).get("id") or ""),
        }
        for key in ("length_cm", "width_cm", "height_cm"):
            initial[key] = (document.get("dimensions") or {}).get(key)

        for prefix, _ in PERSONS:
            person = document.get(prefix) or {}
            for path in person_form_fields():
                value = person
                for key in path.split("."):
                    value = (value or {}).get(key)
                if path == "passport.issued_at":
                    value = datetime_to_date(value)
                initial[form_name(prefix, path)] = value
        return initial

    def person_document(self, prefix):
        """Вложенный документ участника из полей формы с префиксом prefix."""
        data = self.cleaned_data
        person = {"address": {}, "passport": {}}
        for path in person_form_fields():
            value = data[form_name(prefix, path)]
            if path == "passport.issued_at":
                value = date_to_datetime(value)
            if value == "":
                value = None
            if "." in path:
                group, key = path.split(".")
                person[group][key] = value
            else:
                person[path] = value
        return person

    def to_document(self):
        data = self.cleaned_data
        courier = None
        if data["courier"]:
            courier_document = self.couriers.get(data["courier"])
            courier = courier_snapshot(courier_document["_id"], courier_document)

        return {
            "tracking_number": data["tracking_number"],
            "sender": self.person_document("sender"),
            "recipient": self.person_document("recipient"),
            "weight_kg": float(data["weight_kg"]),
            "dimensions": {
                "length_cm": data["length_cm"],
                "width_cm": data["width_cm"],
                "height_cm": data["height_cm"],
            },
            "courier": courier,
            "status": data["status"],
            "sent_at": data["sent_at"],
            "received_at": data["received_at"],
        }
