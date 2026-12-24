from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.urls import reverse
from django.utils import timezone
from django.views.generic import TemplateView

from main.db import ReceiptRepository
from main.documents import STATUS_CHOICES, format_money, format_value, person_short_name, receipt_items_label
from main.forms import CardFilterForm

STATUS_COLORS = {
    "accepted": "bg-gray-200 text-gray-800",
    "in_transit": "bg-blue-100 text-blue-800",
    "delivered": "bg-green-100 text-green-800",
    "returned": "bg-red-100 text-red-800",
}
WAITING_COLOR = "bg-yellow-100 text-yellow-800"


class CardsView(TemplateView):
    """
    Главная страница - карточки, как в маркетплейсе.

    Карточка - это товарный чек вместе с его посылкой: оба документа
    объединяются одним запросом aggregate с $lookup (ReceiptRepository.cards).
    Клик по карточке открывает чек, кнопка "Посылка" - посылку,
    а если посылки ещё нет - "Оформить доставку" создаёт её по этому чеку.
    """

    template_name = "main/common/cards.html"
    paginate_by = 12

    def with_next(self, url, **params):
        """Ссылка с возвратом на эту же страницу карточек (параметр next)."""
        params["next"] = self.request.get_full_path()
        return f"{url}?{urlencode(params)}"

    def build_card(self, document):
        parcel = document.get("parcel")
        customer = document.get("customer") or {}
        store = document.get("store") or {}
        card = {
            "title": receipt_items_label(document),
            "items_count": sum(item.get("quantity") or 0 for item in document.get("items") or []),
            "total": format_money(document.get("total")),
            "receipt_number": document.get("receipt_number"),
            "purchased_at": timezone.localtime(document["purchased_at"]).strftime("%d.%m.%Y"),
            "store": store.get("name"),
            "store_city": (store.get("address") or {}).get("city"),
            "customer": person_short_name(customer),
            "customer_city": (customer.get("address") or {}).get("city"),
            "receipt_url": self.with_next(reverse("main:receipt_edit", args=[document["_id"]])),
            "parcel": None,
        }

        if parcel is None:
            card["status_label"] = "Ожидает отправки"
            card["status_color"] = WAITING_COLOR
            card["parcel_url"] = self.with_next(
                reverse("main:parcel_create"), receipt=str(document["_id"])
            )
            return card

        card["status_label"] = dict(STATUS_CHOICES).get(parcel.get("status"), parcel.get("status"))
        card["status_color"] = STATUS_COLORS.get(parcel.get("status"), WAITING_COLOR)
        card["parcel_url"] = self.with_next(reverse("main:parcel_edit", args=[parcel["_id"]]))
        card["parcel"] = {
            "tracking_number": parcel.get("tracking_number"),
            "route": (
                f"{(parcel.get('sender') or {}).get('address', {}).get('city')} – "
                f"{(parcel.get('recipient') or {}).get('address', {}).get('city')}"
            ),
            "weight": format_value(parcel.get("weight_kg"), "float"),
            "courier": person_short_name(parcel.get("courier")),
            "sent_at": format_value(parcel.get("sent_at"), "datetime"),
            "received_at": format_value(parcel.get("received_at"), "datetime")
            if parcel.get("received_at")
            else None,
        }
        return card

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        receipts = ReceiptRepository()
        form = CardFilterForm(self.request.GET or None, store_names=receipts.store_names())
        receipt_query, card_query = form.get_queries()

        paginator = Paginator(receipts.cards(receipt_query, card_query), self.paginate_by)
        page_obj = paginator.get_page(self.request.GET.get("page"))

        context["title"] = "Заказы и доставка"
        context["form"] = form
        context["page_obj"] = page_obj
        context["is_paginated"] = page_obj.has_other_pages()
        context["cards"] = [self.build_card(document) for document in page_obj.object_list]
        context["receipt_create_url"] = self.with_next(reverse("main:receipt_create"))
        return context
