__all__ = [
    "ParcelForm",
]

from decimal import Decimal

from django import forms
from django.utils import timezone

from main.common.widgets import RelatedPickerWidget
from main.db import ParcelRepository, ReceiptRepository
from main.db.repository import receipt_snapshot
from main.documents import STATUS_CHOICES, TRANSPORT_CHOICES

from .base import DocumentForm, date_to_datetime, datetime_to_date
from .validators import (
    normalize_phone,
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


def courier_form_fields():
    """Поля курьера: вложенный документ courier внутри посылки."""
    return {
        "last_name": forms.CharField(label="Фамилия курьера", max_length=60),
        "first_name": forms.CharField(label="Имя курьера", max_length=60),
        "middle_name": forms.CharField(label="Отчество курьера", max_length=60, required=False),
        "phone": forms.CharField(label="Телефон курьера", max_length=25),
        "transport": forms.ChoiceField(label="Транспорт", choices=TRANSPORT_CHOICES),
    }


def form_name(prefix, path):
    return f"{prefix}_{path.replace('.', '_')}"


def receipt_parcel_size(receipt):
    """
    Масса и габариты посылки по товарам чека: масса - сумма масс всех
    единиц товара, длина и ширина - наибольшие среди товаров,
    высота - товары складываются стопкой (не больше 500 см).
    """
    items = receipt.get("items") or []
    weight = sum((item.get("weight_kg") or 0) * (item.get("quantity") or 0) for item in items)
    return {
        "weight_kg": round(weight, 2),
        "length_cm": max((item.get("length_cm") or 0 for item in items), default=0),
        "width_cm": max((item.get("width_cm") or 0 for item in items), default=0),
        "height_cm": min(
            sum((item.get("height_cm") or 0) * (item.get("quantity") or 0) for item in items),
            500,
        ),
    }


class ParcelForm(DocumentForm):
    """
    Форма посылки. Посылка самодостаточна: отправитель, получатель и курьер -
    вложенные документы. Их поля создаются в setup_fields с префиксами
    sender_ / recipient_ / courier_. С чеком посылка связана ссылкой
    receipt (один чек - одна посылка), чек выбирается через список.
    """

    document_type = "parcel"
    reference_fields = {"receipt": "receipt"}

    tracking_number = forms.CharField(label="Трек-номер", max_length=20)
    receipt = forms.CharField(label="Товарный чек")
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
        self.fieldsets = [("Посылка", ["tracking_number", "receipt", "status"])]
        self.field_paths = {}

        groups = [
            *((prefix, title, person_form_fields()) for prefix, title in PERSONS),
            ("courier", "Курьер", courier_form_fields()),
        ]
        for prefix, title, fields in groups:
            names = []
            for path, field in fields.items():
                name = form_name(prefix, path)
                self.fields[name] = field
                self.field_paths[name] = f"{prefix}.{path}"
                names.append(name)
            self.fieldsets.append((title, names))

        self.fieldsets += [
            ("Масса и габариты", ["weight_kg", "length_cm", "width_cm", "height_cm"]),
            ("Даты", ["sent_at", "received_at"]),
        ]

        self.receipts = ReceiptRepository()
        self.fields["receipt"].widget = RelatedPickerWidget(get_label=self.receipt_label)

    def get_field_path(self, name):
        return self.field_paths.get(name, name)

    def receipt_label(self, receipt_id):
        receipt = self.receipts.get(receipt_id)
        if receipt is None:
            return None
        return f"{receipt['receipt_number']} от {timezone.localtime(receipt['purchased_at']):%d.%m.%Y}"

    def clean_receipt(self):
        receipt = self.receipts.get(self.cleaned_data["receipt"])
        if receipt is None:
            raise forms.ValidationError("Чек не найден - выберите его заново.")
        if ParcelRepository().exists({"receipt.id": receipt["_id"]}, exclude_pk=self.pk):
            raise forms.ValidationError("По этому чеку посылка уже оформлена.")
        self.receipt_document = receipt
        return str(receipt["_id"])

    def clean_courier_phone(self):
        phone = normalize_phone(self.cleaned_data["courier_phone"])
        if not 10 <= len(phone.lstrip("+")) <= 15:
            raise forms.ValidationError("В номере телефона должно быть от 10 до 15 цифр.")
        return phone

    @classmethod
    def initial_from_receipt(cls, receipt):
        """
        Начальные значения посылки по чеку: получатель - покупатель
        (ФИО и адрес), адрес отправителя - адрес магазина,
        масса и габариты - по товарам чека.
        """
        customer = receipt.get("customer") or {}
        address = customer.get("address") or {}
        store_address = (receipt.get("store") or {}).get("address") or {}
        return {
            "receipt": str(receipt["_id"]),
            form_name("recipient", "last_name"): customer.get("last_name"),
            form_name("recipient", "first_name"): customer.get("first_name"),
            form_name("recipient", "middle_name"): customer.get("middle_name"),
            form_name("recipient", "address.city"): address.get("city"),
            form_name("recipient", "address.street"): address.get("street"),
            form_name("recipient", "address.postal_code"): address.get("postal_code"),
            form_name("sender", "address.city"): store_address.get("city"),
            form_name("sender", "address.street"): store_address.get("street"),
            form_name("sender", "address.postal_code"): store_address.get("postal_code"),
            **receipt_parcel_size(receipt),
        }

    def clean_tracking_number(self):
        tracking_number = self.cleaned_data["tracking_number"].strip().upper()
        if ParcelRepository().exists({"tracking_number": tracking_number}, exclude_pk=self.pk):
            raise forms.ValidationError("Посылка с таким трек-номером уже есть.")
        return tracking_number

    def clean(self):
        """
        Проверки, которые зависят от нескольких полей или от текущего времени:
        даты не в будущем, получение не раньше отправления, статус согласован
        с датой получения, паспорт выдан до отправки посылки,
        посылка отправлена не раньше покупки по чеку.
        """
        cleaned_data = super().clean()
        sent_at = cleaned_data.get("sent_at")
        received_at = cleaned_data.get("received_at")
        status = cleaned_data.get("status")
        now = timezone.now()

        if sent_at and sent_at > now:
            self.add_error("sent_at", "Дата отправления не может быть в будущем.")
        receipt = getattr(self, "receipt_document", None)
        if sent_at and receipt and sent_at < receipt["purchased_at"]:
            self.add_error("sent_at", "Посылка не может быть отправлена раньше покупки по чеку.")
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
            "receipt": str((document.get("receipt") or {}).get("id") or ""),
        }
        courier = document.get("courier") or {}
        for path in courier_form_fields():
            initial[form_name("courier", path)] = courier.get(path)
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
        courier = {
            path: data[form_name("courier", path)] or None for path in courier_form_fields()
        }
        return {
            "tracking_number": data["tracking_number"],
            "receipt": receipt_snapshot(self.receipt_document),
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
