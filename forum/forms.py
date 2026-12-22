from django import forms
from django.utils.translation import gettext_lazy as _

from core.content_wizard import RICH_TEXT, TranslatedField, terms_confirmation_field

from .models import Category, ForumPost

FORUM_POST_FIELDS = (
    TranslatedField("title", _("Titel"), max_length=ForumPost._meta.get_field("title").max_length),
    TranslatedField("content", _("Inhalt"), RICH_TEXT),
)


class ForumPostDetailsForm(forms.Form):
    category = forms.ModelChoiceField(queryset=Category.objects.order_by("pk"), label=_("Kategorie"), empty_label=None)
    is_truth = terms_confirmation_field(
        _(
            "Ich bestätige, dass dies eine ernst gemeinte Frage ist und dass sie mit den "
            '<a href="%(url)s">Nutzungsbedingungen</a> übereinstimmt.'
        )
    )
