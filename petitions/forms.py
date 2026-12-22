from django import forms
from django.utils.translation import gettext_lazy as _

from core.all_messages import all_messages
from core.content_wizard import RICH_TEXT, TranslatedField, terms_confirmation_field

from .models import Category, Petition, Update

MIN_GOAL = 10
MAX_GOAL = 2_000_000_000  # fits the database integer column
DEFAULT_GOAL = 100

PETITION_FIELDS = (
    TranslatedField("title", _("Titel"), max_length=Petition._meta.get_field("title").max_length),
    TranslatedField("content", _("Beschreibung"), RICH_TEXT),
)
UPDATE_FIELDS = (
    TranslatedField("title", _("Titel"), max_length=Update._meta.get_field("title").max_length),
    TranslatedField("content", _("Inhalt"), RICH_TEXT),
)
TERMS_CONFIRMATION = _(
    'Ich bestätige, dass alle Angaben mit den <a href="%(url)s">Nutzungsbedingungen</a> übereinstimmen.'
)


def goal_field() -> forms.IntegerField:
    return forms.IntegerField(
        label=_("Ziel"),
        min_value=MIN_GOAL,
        max_value=MAX_GOAL,
        initial=DEFAULT_GOAL,
        help_text=_("Das Ziel kann im Nachhinein aktualisiert werden"),
        error_messages={
            "invalid": all_messages["goal_not_a_number"],
            "min_value": all_messages["goal_too_small"],
            "max_value": all_messages["goal_too_big"],
        },
    )


class PetitionDetailsForm(forms.Form):
    goal = goal_field()
    category = forms.ModelChoiceField(queryset=Category.objects.order_by("pk"), label=_("Kategorie"), empty_label=None)
    is_truth = terms_confirmation_field(TERMS_CONFIRMATION)


class UpdateDetailsForm(forms.Form):
    is_truth = terms_confirmation_field(TERMS_CONFIRMATION)


class GoalForm(forms.Form):
    goal = goal_field()
