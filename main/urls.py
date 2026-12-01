from django.urls import path, register_converter

from .converters import ObjectIdConverter
from .views.documents import (
    CourierCreateView,
    CourierDeleteView,
    CourierListView,
    CourierUpdateView,
    ParcelCreateView,
    ParcelDeleteView,
    ParcelListView,
    ParcelUpdateView,
)
from .views.index import IndexView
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


urlpatterns = [
    path("", IndexView.as_view(), name="index"),
    path("reports/documents/", DocumentReportView.as_view(), name="document_report"),
    path(
        "reports/documents/pdf/",
        DocumentReportPdfView.as_view(),
        name="document_report_pdf",
    ),
    *crud_paths(
        "parcels",
        "parcel",
        ParcelListView,
        ParcelCreateView,
        ParcelUpdateView,
        ParcelDeleteView,
    ),
    *crud_paths(
        "couriers",
        "courier",
        CourierListView,
        CourierCreateView,
        CourierUpdateView,
        CourierDeleteView,
    ),
]
