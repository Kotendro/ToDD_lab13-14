from bson import ObjectId


class ObjectIdConverter:
    """Конвертер маршрута для _id документа MongoDB (24 hex-символа)."""

    regex = "[0-9a-f]{24}"

    def to_python(self, value):
        return ObjectId(value)

    def to_url(self, value):
        return str(value)
