__all__ = [
    "normalize_phone",
    "letters_validator",
    "phone_validator",
    "passport_series_validator",
    "passport_number_validator",
    "postal_code_validator",
    "tracking_number_validator",
]

import re

from django.core.validators import RegexValidator


def normalize_phone(value):
    """Телефон без пробелов, скобок и дефисов: +7 (900) 000-00-01 -> +79000000001."""
    value = value.strip()
    digits = re.sub(r"\D", "", value)
    return f"+{digits}" if value.startswith("+") else digits

letters_validator = RegexValidator(
    r"^[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё\s'-]*$",
    "Допустимы только буквы, пробел, дефис и апостроф.",
)
phone_validator = RegexValidator(
    r"^\+?[\d\s()-]*\d[\d\s()-]*$",
    "Допустимы только цифры, +, пробел, скобки и дефис.",
)
passport_series_validator = RegexValidator(r"^\d{4}$", "Серия паспорта - 4 цифры.")
passport_number_validator = RegexValidator(r"^\d{6}$", "Номер паспорта - 6 цифр.")
postal_code_validator = RegexValidator(r"^\d{6}$", "Индекс - 6 цифр.")
tracking_number_validator = RegexValidator(
    r"^[A-Za-z0-9-]+$",
    "Допустимы только латинские буквы, цифры и дефис.",
)
