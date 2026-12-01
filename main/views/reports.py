from urllib.parse import urlencode

from django.http import HttpResponse
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView

from main.reports import REPORT_TYPES, get_report_type
from main.reports.pdf import build_pdf_filename, build_report_pdf


class DocumentReportView(TemplateView):
    """
    Страница отчёта: выбор типа документов (type), параметры отбора
    (та же форма фильтров, что и у списка), таблица и ссылка на PDF.
    Отчёт строится только после нажатия "Создать" (submitted=1).
    """

    template_name = "main/reports/document_report.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        report_type = get_report_type(self.request.GET.get("type"))
        requested = self.request.GET.get("submitted") == "1"
        form = report_type.get_form(self.request.GET if requested else None)

        context["title"] = "Отчёт по документам"
        context["report_type"] = report_type
        context["report_types"] = [
            {
                "key": key,
                "title": item.document_title,
                "url": f"?{urlencode({'type': key})}",
                "is_active": key == report_type.key,
            }
            for key, item in REPORT_TYPES.items()
        ]
        context["form"] = form
        context["report"] = None
        context["pdf_url"] = None

        if requested:
            context["report"] = report_type.build(form)
            query = self.request.GET.copy()
            query.pop("submitted", None)
            context["pdf_url"] = f"{reverse('main:document_report_pdf')}?{query.urlencode()}"

        return context


class DocumentReportPdfView(View):
    """Скачивание отчёта по документам в PDF с теми же параметрами."""

    http_method_names = ["get"]

    def get(self, request):
        report_type = get_report_type(request.GET.get("type"))
        report = report_type.build(report_type.get_form(request.GET))

        response = HttpResponse(build_report_pdf(report), content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="{build_pdf_filename(report_type.key)}"'
        )
        return response
