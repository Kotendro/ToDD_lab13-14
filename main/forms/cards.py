__all__ = [
    "CardFilterForm",
    "WITHOUT_PARCEL",
]

import re
from datetime import datetime, time, timedelta

from django import forms
from django.utils import timezone

from main.documents import STATUS_CHOICES

WITHOUT_PARCEL = "none"


def _day_start(day):
    return timezone.make_aware(datetime.combine(day, time.min))


class CardFilterForm(forms.Form):
    """
    Поиск и фильтры карточек на главной.

    get_queries() возвращает два условия для ReceiptRepository.cards():
    на сам чек (магазин, период покупки) и на объединённую карточку
    (поиск, который смотрит и в чек, и в посылку, и статус доставки).
    """

    q = forms.CharField(
        label="Поиск",
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Номер чека, фамилия, товар или трек-номер"}),
    )
    store = forms.ChoiceField(label="Магазин", required=False)
    status = forms.ChoiceField(
        label="Доставка",
        required=False,
        choices=[("", "Все"), (WITHOUT_PARCEL, "Ожидает отправки"), *STATUS_CHOICES],
    )
    purchased_from = forms.DateField(
        label="Куплено с",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    purchased_to = forms.DateField(
        label="по",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    def __init__(self, *args, store_names=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["store"].choices = [("", "Все магазины"), *((name, name) for name in store_names)]

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("purchased_from")
        end = cleaned_data.get("purchased_to")
        if start and end and start > end:
            self.add_error("purchased_to", "Дата «по» раньше даты «с».")
        return cleaned_data

    def get_queries(self):
        """
        Условия для поиска карточек. Берутся только корректно заполненные
        поля: неверное значение в одном фильтре не отключает остальные.
        """
        values = {}
        if self.is_bound:
            self.is_valid()
            values = self.cleaned_data

        receipt_query = {}
        if values.get("store"):
            receipt_query["store.name"] = values["store"]
        period = {}
        if values.get("purchased_from"):
            period["$gte"] = _day_start(values["purchased_from"])
        if values.get("purchased_to"):
            period["$lt"] = _day_start(values["purchased_to"] + timedelta(days=1))
        if period:
            receipt_query["purchased_at"] = period

        card_query = {}
        if values.get("q"):
            pattern = {"$regex": re.escape(values["q"].strip()), "$options": "i"}
            card_query["$or"] = [
                {"receipt_number": pattern},
                {"customer.last_name": pattern},
                {"items.name": pattern},
                {"parcel.tracking_number": pattern},
            ]
        status = values.get("status")
        if status == WITHOUT_PARCEL:
            card_query["parcel"] = None
        elif status:
            card_query["parcel.status"] = status

        return receipt_query, card_query
