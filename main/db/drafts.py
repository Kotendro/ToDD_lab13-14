__all__ = [
    "DRAFT_LIFETIME_SECONDS",
    "FormDraftRepository",
]

import uuid

from django.utils import timezone

from .connection import DRAFT_LIFETIME_SECONDS, get_db


class FormDraftRepository:
    """
    Черновики форм: то, что пользователь уже ввёл в форму, пока он
    ушёл на страницу списка выбирать связанный документ (например, курьера).

    Хранятся в коллекции form_drafts. На поле created_at стоит TTL-индекс
    (main/db/connection.py): MongoDB сама удаляет черновик через
    DRAFT_LIFETIME_SECONDS, даже если пользователь не вернулся на форму.
    """

    collection_name = "form_drafts"

    def __init__(self, db=None):
        self.collection = (db if db is not None else get_db())[self.collection_name]

    def save(self, *, data, field_name, return_url, form_title, field_title):
        """Сохранить черновик и вернуть его ключ (он передаётся в адресе как ?pick=...)."""
        key = uuid.uuid4().hex[:12]
        self.collection.insert_one(
            {
                "_id": key,
                "data": data,
                "field_name": field_name,
                "return_url": return_url,
                "form_title": form_title,
                "field_title": field_title,
                "created_at": timezone.now(),
            }
        )
        return key

    def get(self, key):
        if not key:
            return None
        return self.collection.find_one({"_id": str(key)})

    def pop(self, key):
        """Забрать черновик и удалить его (после возврата на форму он больше не нужен)."""
        if not key:
            return None
        return self.collection.find_one_and_delete({"_id": str(key)})
