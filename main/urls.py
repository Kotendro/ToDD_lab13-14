from django.urls import path, register_converter

from .converters import ObjectIdConverter
from .views.documents import (
    ParcelCreateView,
    ParcelDeleteView,
    ParcelListView,
    ParcelUpdateView,
    ReceiptCreateView,
    ReceiptDeleteView,
    ReceiptListView,
    ReceiptUpdateView,
)
from .views.index import CardsView
from .views.reports import DocumentReportPdfView, DocumentReportView

app_name = "main"

register_converter(ObjectIdConverter, "objectid")


def crud_paths(prefix, name, list_view, create_view, update_view, delete_view):
    return [
        path(f"{prefix}/", list_view.as_view(), name=f"{name}_list"),
        path(f"{prefix}/create/", create_view.as_view(), name=f"{name}_create"),
        path(f"{prefix}/<objectid:pk>/edit/", update_view.as_view(), name=f"{name}_edit"),
        path(f"{prefix}/<objectid:pk>/delete/", delete_view.as_view(), name=f"{name}_delete"),
    ]


def report_paths(prefix, key):
    return [
        path(
            f"reports/{prefix}/",
            DocumentReportView.as_view(report_key=key),
            name=f"{key}_report",
        ),
        path(
            f"reports/{prefix}/pdf/",
            DocumentReportPdfView.as_view(report_key=key),
            name=f"{key}_report_pdf",
        ),
    ]


urlpatterns = [
    path("", CardsView.as_view(), name="index"),
    *report_paths("receipts", "receipt"),
    *report_paths("parcels", "parcel"),
    *crud_paths(
        "receipts",
        "receipt",
        ReceiptListView,
        ReceiptCreateView,
        ReceiptUpdateView,
        ReceiptDeleteView,
    ),
    *crud_paths(
        "parcels",
        "parcel",
        ParcelListView,
        ParcelCreateView,
        ParcelUpdateView,
        ParcelDeleteView,
    ),
]
