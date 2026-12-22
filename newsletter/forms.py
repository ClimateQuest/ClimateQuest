from django import forms
from django.utils.translation import gettext_lazy as _

from core.content_wizard import RICH_TEXT, TranslatedField

from .models import Newsletter

NEWSLETTER_FIELDS = (
    TranslatedField("title", _("Titel"), max_length=Newsletter._meta.get_field("title").max_length),
    TranslatedField("content", _("Inhalt"), RICH_TEXT),
)


class NewsletterDetailsForm(forms.Form):
    confirm_sending = forms.BooleanField(
        label=_("Ich möchte diesen Newsletter jetzt an alle Abonnenten senden."),
        error_messages={"required": _("Bestätige, dass der Newsletter versendet werden soll.")},
    )
