__all__ = [
    "PICK_PARAM",
    "RelatedPickerWidget",
]

from django import forms

PICK_PARAM = "pick"


class RelatedPickerWidget(forms.Widget):
    """
    Выбор связанного документа через страницу списка вместо огромного select.

    Рисует скрытое поле со значением (id документа), поле только для чтения
    с подписью выбранного документа и кнопку "Выбрать...". Кнопка отправляет
    форму с параметром pick=<имя поля> - вьюха сохраняет введённое в черновик
    и переводит на список (main/views/common/base.py).

    get_label(value) - функция, которая по id возвращает подпись или None.
    """

    template_name = "main/widgets/related_picker.html"

    def __init__(self, get_label, attrs=None):
        super().__init__(attrs)
        self.get_label = get_label

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        label = self.get_label(value) if value not in (None, "") else None
        context["widget"]["display"] = label or ""
        context["widget"]["pick_param"] = PICK_PARAM
        return context
