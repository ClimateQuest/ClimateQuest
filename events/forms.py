from datetime import timedelta

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.all_messages import all_messages
from core.content_wizard import RICH_TEXT, TranslatedField, terms_confirmation_field

from .models import Event

FORM_DATETIME_FORMAT = "%Y-%m-%dT%H:%M"
MIN_LEAD_TIME = timedelta(days=1)
DEFAULT_LEAD_TIME = timedelta(days=2)

EVENT_FIELDS = (
    TranslatedField("name", _("Name"), max_length=Event._meta.get_field("name").max_length),
    TranslatedField("description", _("Beschreibung"), RICH_TEXT),
)


def _local_input_value(moment) -> str:
    """``datetime-local`` value of ``moment`` in the visitor's time zone (activated by UserTimeZoneMiddleware)."""
    return timezone.localtime(moment).strftime(FORM_DATETIME_FORMAT)


class EventDetailsForm(forms.Form):
    """Language-independent event data. Date and time are entered and shown in the visitor's time zone."""

    date_time = forms.DateTimeField(
        label=_("Datum und Uhrzeit (Beginn)"),
        input_formats=[FORM_DATETIME_FORMAT],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=FORM_DATETIME_FORMAT),
        error_messages={"invalid": all_messages["invalid_date"]},
    )
    duration = forms.FloatField(
        label=_("geschätze Dauer in Minuten"),
        min_value=0,
        error_messages={"invalid": all_messages["invalid_duration"], "min_value": all_messages["invalid_duration"]},
    )
    adress = forms.CharField(label=_("Adresse"), max_length=Event._meta.get_field("adress").max_length)
    is_truth = terms_confirmation_field(
        _(
            'Ich bestätige, dass alle Angaben der Wahrheit entsprechen und mit den <a href="%(url)s">'
            "Nutzungsbedingungen</a> übereinstimmen. Außerdem verpflichte ich mich, bei dem Event selbst teilzunehmen."
        )
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        now = timezone.now()
        self.fields["date_time"].widget.attrs["min"] = _local_input_value(now + MIN_LEAD_TIME)
        self.fields["date_time"].initial = self.initial.get("date_time") or now + DEFAULT_LEAD_TIME

    def clean_date_time(self):
        """A new date must be at least a day ahead; an unchanged date of an existing event is kept as it is."""
        date_time = self.cleaned_data["date_time"]
        stored = self.initial.get("date_time")
        is_unchanged = stored is not None and _local_input_value(stored) == _local_input_value(date_time)
        if not is_unchanged and date_time < timezone.now() + MIN_LEAD_TIME:
            raise forms.ValidationError(all_messages["date_must_be_tomorrow"])
        return date_time
