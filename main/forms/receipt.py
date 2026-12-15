__all__ = [
    "ReceiptForm",
    "ReceiptItemForm",
]

from decimal import Decimal

from django import forms
from django.utils import timezone

from main.common.input_rules import apply_input_rule, get_input_rule
from main.db import ReceiptRepository

from .base import DocumentForm
from .validators import normalize_phone, postal_code_validator

DATETIME_WIDGET = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")
DATETIME_FORMATS = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
ITEM_FIELDS = (
    "name",
    "article",
    "quantity",
    "price",
    "weight_kg",
    "length_cm",
    "width_cm",
    "height_cm",
)


def address_form_fields():
    return {
        "address.city": forms.CharField(label="Город", max_length=80),
        "address.street": forms.CharField(label="Улица, дом", max_length=150),
        "address.postal_code": forms.CharField(
            label="Индекс",
            max_length=6,
            validators=[postal_code_validator],
        ),
    }


def store_form_fields():
    return {
        "name": forms.CharField(label="Название магазина", max_length=100),
        **address_form_fields(),
    }


def customer_form_fields():
    return {
        "last_name": forms.CharField(label="Фамилия", max_length=60),
        "first_name": forms.CharField(label="Имя", max_length=60),
        "middle_name": forms.CharField(label="Отчество", max_length=60, required=False),
        "phone": forms.CharField(label="Телефон", max_length=25),
        **address_form_fields(),
    }


def form_name(prefix, path):
    return f"{prefix}_{path.replace('.', '_')}"


class ReceiptItemForm(forms.Form):
    """Одна строка списка товаров в чеке (элемент массива items)."""

    name = forms.CharField(label="Товар", max_length=120)
    article = forms.CharField(label="Артикул", max_length=20)
    quantity = forms.IntegerField(label="Кол-во", min_value=1, max_value=100)
    price = forms.DecimalField(
        label="Цена, ₽",
        min_value=Decimal("0.01"),
        max_value=Decimal("9999999"),
        max_digits=9,
        decimal_places=2,
    )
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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, form_field in self.fields.items():
            apply_input_rule(form_field, get_input_rule("receipt", f"items.{name}", form_field))

    def clean_article(self):
        return self.cleaned_data["article"].strip().upper()


class BaseReceiptItemFormSet(forms.BaseFormSet):
    default_error_messages = {
        "too_few_forms": "Добавьте в чек хотя бы один товар.",
        "too_many_forms": "В чеке может быть не больше %(num)d товаров.",
    }


ReceiptItemFormSet = forms.formset_factory(
    ReceiptItemForm,
    formset=BaseReceiptItemFormSet,
    extra=0,
    min_num=1,
    validate_min=True,
    max_num=50,
    validate_max=True,
    can_delete=True,
)


class ReceiptForm(DocumentForm):
    """
    Форма товарного чека. Магазин и покупатель - вложенные документы
    (поля с префиксами store_ / customer_), список товаров - массив items,
    он редактируется набором форм ReceiptItemFormSet (self.item_formset).
    Форма считается заполненной верно, только если верны и все строки товаров.
    Сумма чека считается по товарам при сохранении.
    """

    document_type = "receipt"

    receipt_number = forms.CharField(label="Номер чека", max_length=20)
    purchased_at = forms.DateTimeField(
        label="Дата и время покупки",
        input_formats=DATETIME_FORMATS,
        widget=DATETIME_WIDGET,
    )

    def setup_fields(self):
        self.fieldsets = [("Чек", ["receipt_number", "purchased_at"])]
        self.field_paths = {}

        for prefix, title, fields in (
            ("store", "Магазин", store_form_fields()),
            ("customer", "Покупатель", customer_form_fields()),
        ):
            names = []
            for path, field in fields.items():
                name = form_name(prefix, path)
                self.fields[name] = field
                self.field_paths[name] = f"{prefix}.{path}"
                names.append(name)
            self.fieldsets.append((title, names))

        self.item_formset = ReceiptItemFormSet(
            self.data if self.is_bound else None,
            initial=self.initial.get("items"),
            prefix="items",
        )

    def get_field_path(self, name):
        return self.field_paths.get(name, name)

    def is_valid(self):
        form_valid = super().is_valid()
        items_valid = self.item_formset.is_valid()
        return form_valid and items_valid

    def clean_receipt_number(self):
        number = self.cleaned_data["receipt_number"].strip().upper()
        if ReceiptRepository().exists({"receipt_number": number}, exclude_pk=self.pk):
            raise forms.ValidationError("Чек с таким номером уже есть.")
        return number

    def clean_purchased_at(self):
        purchased_at = self.cleaned_data["purchased_at"]
        if purchased_at > timezone.now():
            raise forms.ValidationError("Дата покупки не может быть в будущем.")
        return purchased_at

    def clean_customer_phone(self):
        phone = normalize_phone(self.cleaned_data["customer_phone"])
        if not 10 <= len(phone.lstrip("+")) <= 15:
            raise forms.ValidationError("В номере телефона должно быть от 10 до 15 цифр.")
        return phone

    @classmethod
    def document_to_initial(cls, document):
        initial = {
            "receipt_number": document.get("receipt_number"),
            "purchased_at": document.get("purchased_at"),
            "items": [
                {name: item.get(name) for name in ITEM_FIELDS}
                for item in document.get("items") or []
            ],
        }
        for prefix, fields in (("store", store_form_fields()), ("customer", customer_form_fields())):
            part = document.get(prefix) or {}
            for path in fields:
                value = part
                for key in path.split("."):
                    value = (value or {}).get(key)
                initial[form_name(prefix, path)] = value
        return initial

    def part_document(self, prefix, fields):
        """Вложенный документ (магазин или покупатель) из полей с префиксом prefix."""
        part = {"address": {}}
        for path in fields:
            value = self.cleaned_data[form_name(prefix, path)] or None
            if "." in path:
                group, key = path.split(".")
                part[group][key] = value
            else:
                part[path] = value
        return part

    def items_document(self):
        """Массив товаров из заполненных строк (строки с галочкой "Удалить" пропускаются)."""
        items = []
        for item_form in self.item_formset.forms:
            data = item_form.cleaned_data
            if not data or data.get("DELETE"):
                continue
            item = {name: data[name] for name in ITEM_FIELDS}
            item["price"] = float(item["price"])
            item["weight_kg"] = float(item["weight_kg"])
            items.append(item)
        return items

    def to_document(self):
        items = self.items_document()
        return {
            "receipt_number": self.cleaned_data["receipt_number"],
            "purchased_at": self.cleaned_data["purchased_at"],
            "store": self.part_document("store", store_form_fields()),
            "customer": self.part_document("customer", customer_form_fields()),
            "items": items,
            "total": round(sum(item["price"] * item["quantity"] for item in items), 2),
        }
