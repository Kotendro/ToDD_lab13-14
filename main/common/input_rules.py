__all__ = [
    "DOCUMENT_INPUT_RULES",
    "RULE_VALIDATORS",
    "get_input_rule",
    "apply_input_rule",
]

from django import forms
from django.core.validators import RegexValidator

PERSON_INPUT_RULES = {
    "last_name": "letters",
    "first_name": "letters",
    "middle_name": "letters",
    "address.city": "city",
    "address.postal_code": "digits",
    "passport.series": "digits",
    "passport.number": "digits",
}

DOCUMENT_INPUT_RULES = {
    "parcel": {
        "tracking_number": "code",
        **{
            f"{person}.{path}": rule
            for person in ("sender", "recipient")
            for path, rule in PERSON_INPUT_RULES.items()
        },
        "courier.last_name": "letters",
        "courier.first_name": "letters",
        "courier.middle_name": "letters",
        "courier.phone": "phone",
    },
    "receipt": {
        "receipt_number": "code",
        "store.address.city": "city",
        "store.address.postal_code": "digits",
        "customer.last_name": "letters",
        "customer.first_name": "letters",
        "customer.middle_name": "letters",
        "customer.phone": "phone",
        "customer.address.city": "city",
        "customer.address.postal_code": "digits",
        "items.article": "code",
    },
}

RULE_VALIDATORS = {
    "letters": RegexValidator(
        r"^[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё\s'-]*$",
        "Допустимы только буквы, пробел, дефис и апостроф.",
    ),
    "city": RegexValidator(
        r"^[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё\s.()-]*$",
        "Допустимы только буквы, пробел, точка, дефис и скобки.",
    ),
    "phone": RegexValidator(
        r"^\+?[\d\s()-]*\d[\d\s()-]*$",
        "Допустимы только цифры, +, пробел, скобки и дефис.",
    ),
    "digits": RegexValidator(r"^\d+$", "Допустимы только цифры."),
    "code": RegexValidator(r"^[A-Za-z0-9-]+$", "Допустимы только латинские буквы, цифры и дефис."),
}


def get_input_rule(document_type, path, form_field):
    """
    Вид ввода для поля: явное правило из DOCUMENT_INPUT_RULES по пути
    поля в документе, иначе - по типу поля формы. None - ограничений нет.
    """
    rules = DOCUMENT_INPUT_RULES.get(document_type, {})
    if path in rules:
        return rules[path]

    if isinstance(form_field, (forms.DecimalField, forms.FloatField)):
        return "decimal"
    if isinstance(form_field, forms.IntegerField):
        return "integer"
    return None


def apply_input_rule(form_field, rule):
    """
    Настроить поле формы под вид ввода:
        - data-input для static/js/input-rules.js, который не даёт ввести
          лишние символы (type="number" в Firefox пропускает буквы,
          поэтому числа тоже вводятся в текстовый инпут);
        - inputmode для экранной клавиатуры на телефоне;
        - серверный валидатор, если значение пришло в обход JS
          (если у поля уже есть свой, более строгий regex-валидатор,
          например "ровно 4 цифры", второй не добавляется).
    Select, даты и время не трогаются - браузер и так не даёт ввести в них лишнее.
    """
    widget = form_field.widget
    if rule is None or widget.is_hidden or isinstance(
        widget, (forms.Select, forms.DateInput, forms.DateTimeInput, forms.TimeInput)
    ):
        return

    attrs = {"data-input": rule}
    if rule in ("decimal", "integer", "digits"):
        attrs["inputmode"] = "decimal" if rule == "decimal" else "numeric"
    if rule == "phone":
        attrs["inputmode"] = "tel"
    if isinstance(form_field, forms.DecimalField):
        attrs["data-max-digits"] = form_field.max_digits
        attrs["data-decimal-places"] = form_field.decimal_places

    old_attrs = {
        key: value
        for key, value in widget.attrs.items()
        if key not in ("step", "min", "max")
    }
    form_field.widget = forms.TextInput(attrs={**old_attrs, **attrs})

    has_own_pattern = any(isinstance(validator, RegexValidator) for validator in form_field.validators)
    if rule in RULE_VALIDATORS and not has_own_pattern:
        form_field.validators.append(RULE_VALIDATORS[rule])
