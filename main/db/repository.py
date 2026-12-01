__all__ = [
    "DocumentQuery",
    "DocumentRepository",
    "ParcelRepository",
    "CourierRepository",
    "to_object_id",
    "courier_full_name",
    "courier_snapshot",
]

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING

from .connection import get_db


def to_object_id(value):
    """ObjectId из строки или None, если строка не похожа на ObjectId."""
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        return None


class DocumentQuery:
    """
    Ленивый результат find() для Django Paginator.

    Paginator вызывает count() и берёт срез [start:stop] -
    срез превращается в skip/limit запроса к MongoDB,
    поэтому из базы читается только текущая страница.
    """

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
            cursor = self.collection.find(self.query).sort(self.sort).skip(start)
            if key.stop is not None:
                cursor = cursor.limit(max(key.stop - start, 0))
            return list(cursor)
        return list(self.collection.find(self.query).sort(self.sort).skip(key).limit(1))[0]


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


class CourierRepository(DocumentRepository):
    collection_name = "couriers"

    def choices(self, only_active=False):
        """Пары (id, "Фамилия Имя Отчество") для выпадающих списков."""
        query = {"is_active": True} if only_active else {}
        cursor = self.collection.find(
            query,
            {"last_name": 1, "first_name": 1, "middle_name": 1},
        ).sort([("last_name", 1), ("first_name", 1)])
        return [(str(doc["_id"]), courier_full_name(doc)) for doc in cursor]


class ParcelRepository(DocumentRepository):
    collection_name = "parcels"

    def count_by_courier(self, courier_id):
        return self.count({"courier.id": to_object_id(courier_id)})

    def update_courier_snapshot(self, courier_id, courier):
        """
        В посылке хранится копия ФИО и телефона курьера,
        поэтому после изменения курьера копии обновляются во всех его посылках.
        """
        return self.collection.update_many(
            {"courier.id": to_object_id(courier_id)},
            {"$set": {"courier": courier_snapshot(courier_id, courier)}},
        ).modified_count

    def parcels_count_by_courier(self, courier_ids):
        """Словарь {id курьера: количество посылок} одним aggregate-запросом."""
        pipeline = [
            {"$match": {"courier.id": {"$in": list(courier_ids)}}},
            {"$group": {"_id": "$courier.id", "count": {"$sum": 1}}},
        ]
        return {item["_id"]: item["count"] for item in self.collection.aggregate(pipeline)}


def courier_full_name(document):
    parts = [document.get("last_name"), document.get("first_name"), document.get("middle_name")]
    return " ".join(part for part in parts if part)


def courier_snapshot(courier_id, courier):
    """Краткие данные курьера, которые встраиваются в документ посылки."""
    return {
        "id": to_object_id(courier_id),
        "full_name": courier_full_name(courier),
        "phone": courier.get("phone"),
    }
