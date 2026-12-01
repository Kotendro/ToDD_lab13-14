from __future__ import annotations

__all__ = [
    "DocumentReport",
    "BaseDocumentReportType",
    "ParcelReportType",
    "CourierReportType",
    "REPORT_TYPES",
    "get_report_type",
]

from dataclasses import dataclass, field

from pymongo import ASCENDING, DESCENDING

from main.db import CourierRepository, ParcelRepository
from main.documents import (
    COURIER_FILTER_FIELDS,
    COURIER_REPORT_FIELDS,
    PARCEL_FILTER_FIELDS,
    PARCEL_REPORT_FIELDS,
)
from main.documents.fields import format_value
from main.forms import DocumentFilterForm


@dataclass(frozen=True)
class DocumentReport:
    """Готовый отчёт: заголовок, применённые параметры, таблица и итоги."""

    title: str
    applied: list[tuple[str, str]] = field(default_factory=list)
    header: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    totals: list[tuple[str, str]] = field(default_factory=list)
    column_widths: list[float] = field(default_factory=list)

    @property
    def has_data(self) -> bool:
        return bool(self.rows)

    @property
    def parameters_label(self) -> str:
        if not self.applied:
            return "без ограничений"
        return "; ".join(f"{label}: {value}" for label, value in self.applied)


class BaseDocumentReportType:
    """
    Отчёт - список документов одного типа по параметрам.

    Параметры - та же форма фильтров, что и на странице списка
    (filter_fields), колонки отчёта - report_fields.
    Наследник может добавить вычисляемые колонки (get_extra_columns)
    и строку итогов (get_totals).
    column_widths - относительные ширины колонок для PDF.
    """

    key = None
    title = None
    document_title = None
    repository_class = None
    filter_fields = []
    report_fields = []
    sort = [("_id", DESCENDING)]
    column_widths = []

    def get_reference_choices(self):
        return {}

    def get_form(self, data=None):
        return DocumentFilterForm(
            data,
            document_fields=self.filter_fields,
            document_type=self.key,
            reference_choices=self.get_reference_choices(),
        )

    def get_extra_columns(self, documents):
        """Вычисляемые колонки: (заголовки, [значения для каждого документа])."""
        return [], [[] for _ in documents]

    def get_totals(self, documents):
        return [("Всего документов", str(len(documents)))]

    def build(self, form) -> DocumentReport:
        documents = list(
            self.repository_class().find(form.get_query(), self.sort)
        )
        extra_header, extra_values = self.get_extra_columns(documents)

        return DocumentReport(
            title=self.title,
            applied=form.get_applied(),
            header=[report_field.label for report_field in self.report_fields] + extra_header,
            rows=[
                [report_field.render(document) for report_field in self.report_fields] + extra
                for document, extra in zip(documents, extra_values)
            ],
            totals=self.get_totals(documents),
            column_widths=self.column_widths,
        )


class ParcelReportType(BaseDocumentReportType):
    key = "parcel"
    title = "Список посылок"
    document_title = "Посылки"
    repository_class = ParcelRepository
    filter_fields = PARCEL_FILTER_FIELDS
    report_fields = PARCEL_REPORT_FIELDS
    sort = [("sent_at", DESCENDING), ("_id", DESCENDING)]
    column_widths = [11, 11, 18, 11, 7, 9, 14, 9, 10, 10]

    def get_reference_choices(self):
        return {"courier.id": CourierRepository().choices()}

    def get_totals(self, documents):
        total_weight = sum(document.get("weight_kg") or 0 for document in documents)
        delivered = sum(1 for document in documents if document.get("status") == "delivered")
        return [
            ("Посылок", str(len(documents))),
            ("Доставлено", str(delivered)),
            ("Общая масса, кг", format_value(total_weight, "float")),
        ]


class CourierReportType(BaseDocumentReportType):
    key = "courier"
    title = "Список курьеров"
    document_title = "Курьеры"
    repository_class = CourierRepository
    filter_fields = COURIER_FILTER_FIELDS
    report_fields = COURIER_REPORT_FIELDS
    sort = [("last_name", ASCENDING), ("first_name", ASCENDING)]
    column_widths = [30, 16, 18, 12, 10, 14]

    def get_extra_columns(self, documents):
        counts = ParcelRepository().parcels_count_by_courier(
            document["_id"] for document in documents
        )
        return ["Посылок"], [[str(counts.get(document["_id"], 0))] for document in documents]

    def get_totals(self, documents):
        active = sum(1 for document in documents if document.get("is_active"))
        return [
            ("Курьеров", str(len(documents))),
            ("Работают", str(active)),
        ]


REPORT_TYPES = {
    report_type.key: report_type
    for report_type in (ParcelReportType(), CourierReportType())
}


def get_report_type(key):
    """Тип отчёта по ключу из query, по умолчанию - посылки."""
    return REPORT_TYPES.get(key) or REPORT_TYPES["parcel"]
