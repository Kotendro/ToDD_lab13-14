__all__ = [
    "get_client",
    "get_db",
    "ensure_indexes",
]

from django.conf import settings
from pymongo import DESCENDING, MongoClient

DRAFT_LIFETIME_SECONDS = 60 * 60

_client = None
_indexes_ready = False


def get_client():
    """Один MongoClient на процесс: он сам держит пул соединений."""
    global _client
    if _client is None:
        _client = MongoClient(
            settings.MONGO["URI"],
            tz_aware=True,
            serverSelectionTimeoutMS=3000,
        )
    return _client


def get_db():
    """База проекта. При первом обращении создаются индексы."""
    global _indexes_ready
    db = get_client()[settings.MONGO["NAME"]]
    if not _indexes_ready:
        ensure_indexes(db)
        _indexes_ready = True
    return db


def ensure_indexes(db):
    """
    Индексы коллекций. create_index идемпотентен,
    поэтому вызывать можно сколько угодно раз.
    parcels.receipt.id - уникальный: по одному чеку одна посылка.
    Индекс частичный (partialFilterExpression): учитываются только посылки,
    у которых есть ссылка на чек, поэтому старые документы без неё
    не мешают создать индекс.
    receipts.items.name - индекс по полю внутри массива (multikey):
    ускоряет поиск чеков по названию товара.
    form_drafts.created_at - TTL-индекс: MongoDB сама удаляет
    черновики форм старше DRAFT_LIFETIME_SECONDS.
    """
    db.receipts.create_index("receipt_number", unique=True)
    db.receipts.create_index([("purchased_at", DESCENDING)])
    db.receipts.create_index("items.name")
    db.parcels.create_index("tracking_number", unique=True)
    db.parcels.create_index(
        "receipt.id",
        unique=True,
        partialFilterExpression={"receipt.id": {"$type": "objectId"}},
    )
    db.parcels.create_index([("sent_at", DESCENDING)])
    db.parcels.create_index("status")
    db.form_drafts.create_index("created_at", expireAfterSeconds=DRAFT_LIFETIME_SECONDS)
