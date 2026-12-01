from django.urls import reverse
from django.views.generic import TemplateView

from main.db import CourierRepository, ParcelRepository


class IndexView(TemplateView):
    """
    Вьюха - страничка с ссылками на коллекции документов и отчёт.
    """

    template_name = "main/common/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["sections"] = [
            {
                "group": "Документы",
                "items": [
                    {
                        "title": "Посылки",
                        "url": reverse("main:parcel_list"),
                        "count": ParcelRepository().count(),
                    },
                    {
                        "title": "Курьеры",
                        "url": reverse("main:courier_list"),
                        "count": CourierRepository().count(),
                    },
                ],
            },
            {
                "group": "Отчёты",
                "items": [
                    {
                        "title": "Отчёт по документам",
                        "url": reverse("main:document_report"),
                    },
                ],
            },
        ]
        return context
