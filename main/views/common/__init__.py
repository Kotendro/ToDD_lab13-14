from .base import (
    BaseDocumentCreateView,
    BaseDocumentDeleteView,
    BaseDocumentListView,
    BaseDocumentUpdateView,
)
from .mixins import DocumentMixin, ReturnUrlMixin

__all__ = [
    "DocumentMixin",
    "ReturnUrlMixin",
    "BaseDocumentListView",
    "BaseDocumentCreateView",
    "BaseDocumentUpdateView",
    "BaseDocumentDeleteView",
]
