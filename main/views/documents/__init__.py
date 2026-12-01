from .courier import (
    CourierCreateView,
    CourierDeleteView,
    CourierListView,
    CourierUpdateView,
)
from .parcel import (
    ParcelCreateView,
    ParcelDeleteView,
    ParcelListView,
    ParcelUpdateView,
)

__all__ = [
    "CourierListView",
    "CourierCreateView",
    "CourierUpdateView",
    "CourierDeleteView",
    "ParcelListView",
    "ParcelCreateView",
    "ParcelUpdateView",
    "ParcelDeleteView",
]
