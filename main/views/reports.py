from django.http import HttpResponse
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView

from main.reports import get_report_type
from main.reports.pdf import build_pdf_filename, build_report_pdf


class ReportTypeMixin:

    report_key = None # ключ из REPORT_TYPES

    def get_report_type(self):
        return get_report_type(self.report_key)


class DocumentReportView(ReportTypeMixin, TemplateView):
    """Страница отчёта"""

    template_name = "main/reports/document_report.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        report_type = self.get_report_type()
        requested = self.request.GET.get("submitted") == "1"
        form = report_type.get_form(self.request.GET if requested else None)

        context["title"] = f"Отчёт: {report_type.title.lower()}"
        context["report_type"] = report_type
        context["form"] = form
        context["report"] = None
        context["pdf_url"] = None

        if requested:
            context["report"] = report_type.build(form)
            query = self.request.GET.copy()
            query.pop("submitted", None)
            pdf_url = reverse(f"main:{report_type.key}_report_pdf")
            context["pdf_url"] = f"{pdf_url}?{query.urlencode()}"

        return context


class DocumentReportPdfView(ReportTypeMixin, View):
    """Скачивание отчёта в PDF"""

    http_method_names = ["get"]

    def get(self, request):
        report_type = self.get_report_type()
        report = report_type.build(report_type.get_form(request.GET))

        response = HttpResponse(build_report_pdf(report), content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="{build_pdf_filename(report_type.key)}"'
        )
        return response
