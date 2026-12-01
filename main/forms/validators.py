__all__ = [
    "normalize_phone",
    "passport_series_validator",
    "passport_number_validator",
    "postal_code_validator",
]

import re

from django.core.validators import RegexValidator


def normalize_phone(value):
    """Телефон без пробелов, скобок и дефисов: +7 (900) 000-00-01 -> +79000000001."""
    value = value.strip()
    digits = re.sub(r"\D", "", value)
    return f"+{digits}" if value.startswith("+") else digits


passport_series_validator = RegexValidator(r"^\d{4}$", "Серия паспорта - 4 цифры.")
passport_number_validator = RegexValidator(r"^\d{6}$", "Номер паспорта - 6 цифр.")
postal_code_validator = RegexValidator(r"^\d{6}$", "Индекс - 6 цифр.")
