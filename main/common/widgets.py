__all__ = [
    "PICK_PARAM",
    "RelatedPickerWidget",
]

from django import forms

PICK_PARAM = "pick"


class RelatedPickerWidget(forms.Widget):
    """Выбор связанного документа через страницу списка"""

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
