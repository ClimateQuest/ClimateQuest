from django import forms
from django.utils.translation import gettext_lazy as _

from core.content_wizard import RICH_TEXT, TranslatedField, terms_confirmation_field

from .models import Artikel, Category

MAX_NAME_LENGTH = Artikel._meta.get_field("name").max_length

ARTIKEL_FIELDS = (
    TranslatedField("name", _("Name"), max_length=MAX_NAME_LENGTH),
    TranslatedField("content", _("Inhalt"), RICH_TEXT),
)


class ArtikelDetailsForm(forms.Form):
    category = forms.ModelChoiceField(queryset=Category.objects.order_by("pk"), label=_("Kategorie"), empty_label=None)
    is_truth = terms_confirmation_field(
        _(
            "Ich bestätige, dass alle Angaben der Wahrheit entsprechen, mit mindestens zwei Quellen, welche im Text "
            'vorkommen, übereinstimmen und dass der Artikel mit den <a href="%(url)s">Nutzungsbedingungen</a> '
            "übereinstimmt."
        )
    )
