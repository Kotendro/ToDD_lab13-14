__all__ = [
    "DocumentQuery",
    "AggregateQuery",
    "DocumentRepository",
    "ReceiptRepository",
    "ParcelRepository",
    "to_object_id",
    "person_full_name",
    "receipt_snapshot",
]

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING

from .connection import get_db


def to_object_id(value):
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        return None


def person_full_name(person):
    if not person:
        return ""
    parts = [person.get("last_name"), person.get("first_name"), person.get("middle_name")]
    return " ".join(part for part in parts if part)


def receipt_snapshot(receipt):
    return {"id": receipt["_id"], "number": receipt["receipt_number"]}


class DocumentQuery:
    """Обертка find для Django Paginator."""

    def __init__(self, collection, query=None, sort=None):
        self.collection = collection
        self.query = query or {}
        self.sort = sort or [("_id", DESCENDING)]

    def count(self):
        return self.collection.count_documents(self.query)

    def __len__(self):
        return self.count()

    def __iter__(self):
        return iter(self.collection.find(self.query).sort(self.sort))

    def __getitem__(self, key):
        if isinstance(key, slice):
            start = key.start or 0
            if key.stop is not None and key.stop <= start:
                return []
            cursor = self.collection.find(self.query).sort(self.sort).skip(start)
            if key.stop is not None:
                cursor = cursor.limit(key.stop - start)
            return list(cursor)
        return list(self.collection.find(self.query).sort(self.sort).skip(key).limit(1))[0]


class AggregateQuery:
    """Обертка aggregate для Django Paginator."""

    def __init__(self, collection, pipeline):
        self.collection = collection
        self.pipeline = pipeline

    def count(self):
        result = list(self.collection.aggregate([*self.pipeline, {"$count": "total"}]))
        return result[0]["total"] if result else 0

    def __len__(self):
        return self.count()

    def __iter__(self):
        return iter(self.collection.aggregate(self.pipeline))

    def __getitem__(self, key):
        if isinstance(key, slice):
            start, stop = key.start or 0, key.stop
        else:
            start, stop = key, key + 1
        if stop is not None and stop <= start:
            return []
        stages = [{"$skip": start}]
        if stop is not None:
            stages.append({"$limit": stop - start})
        result = list(self.collection.aggregate([*self.pipeline, *stages]))
        return result if isinstance(key, slice) else result[0]


class DocumentRepository:
    """Базовые операции с одной коллекцией: поиск, чтение, вставка, обновление, удаление."""

    collection_name = None

    def __init__(self, db=None):
        self.db = db if db is not None else get_db()
        self.collection = self.db[self.collection_name]

    def find(self, query=None, sort=None):
        return DocumentQuery(self.collection, query, sort)

    def count(self, query=None):
        return self.collection.count_documents(query or {})

    def get(self, pk):
        object_id = to_object_id(pk)
        if object_id is None:
            return None
        return self.collection.find_one({"_id": object_id})

    def insert(self, document):
        return self.collection.insert_one(document).inserted_id

    def update(self, pk, document):
        return self.collection.update_one(
            {"_id": to_object_id(pk)},
            {"$set": document},
        ).matched_count

    def delete(self, pk):
        return self.collection.delete_one({"_id": to_object_id(pk)}).deleted_count

    def exists(self, query, exclude_pk=None):
        if exclude_pk is not None:
            query = {**query, "_id": {"$ne": to_object_id(exclude_pk)}}
        return self.collection.count_documents(query, limit=1) > 0


class ReceiptRepository(DocumentRepository):
    collection_name = "receipts"

    def store_names(self):
        return sorted(self.collection.distinct("store.name"))

    def cards(self, receipt_query=None, card_query=None):
        """Карточки главной страницы"""
        pipeline = [
            {"$match": receipt_query or {}},
            {"$sort": {"purchased_at": DESCENDING, "_id": DESCENDING}},
            {
                "$lookup": {
                    "from": ParcelRepository.collection_name,
                    "localField": "_id",
                    "foreignField": "receipt.id",
                    "as": "parcels",
                }
            },
            {"$addFields": {"parcel": {"$first": "$parcels"}}},
            {"$project": {"parcels": 0}},
        ]
        if card_query:
            pipeline.append({"$match": card_query})
        return AggregateQuery(self.collection, pipeline)


class ParcelRepository(DocumentRepository):
    collection_name = "parcels"

    def get_by_receipt(self, receipt_id):
        return self.collection.find_one({"receipt.id": to_object_id(receipt_id)})

    def update_receipt_snapshot(self, receipt_id, receipt):
        """Обновление номера чека у посылки"""
        return self.collection.update_many(
            {"receipt.id": to_object_id(receipt_id)},
            {"$set": {"receipt.number": receipt["receipt_number"]}},
        ).modified_count

    def statuses_by_receipt(self, receipt_ids):
        """Словарь {id чека: статус посылки} одним запросом"""
        cursor = self.collection.find(
            {"receipt.id": {"$in": list(receipt_ids)}},
            {"receipt.id": 1, "status": 1},
        )
        return {document["receipt"]["id"]: document["status"] for document in cursor}
