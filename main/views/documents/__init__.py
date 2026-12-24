from .parcel import (
    ParcelCreateView,
    ParcelDeleteView,
    ParcelListView,
    ParcelUpdateView,
)
from .receipt import (
    ReceiptCreateView,
    ReceiptDeleteView,
    ReceiptListView,
    ReceiptUpdateView,
)

__all__ = [
    "ParcelListView",
    "ParcelCreateView",
    "ParcelUpdateView",
    "ParcelDeleteView",
    "ReceiptListView",
    "ReceiptCreateView",
    "ReceiptUpdateView",
    "ReceiptDeleteView",
]
