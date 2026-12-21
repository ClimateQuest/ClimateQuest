"""Reusable multi-language creation/edit wizard for user content (articles, petitions, events, newsletters, ...).

Step 1 chooses the languages, then there is one step per chosen language with the translated fields, and a final
"details" step with the content type's own, language-independent fields. All steps are part of one HTML form (the
browser shows them one at a time, see ``static/js/content-wizard.js``), so nothing typed is lost when moving between
steps. The server validates everything on submit and reports every error with its step and language.

The languages come from ``settings.LANGUAGES``; a new language appears here without any code change.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from django import forms
from django.urls import reverse
from django.utils import translation
from django.utils.functional import Promise, lazy
from django.utils.html import escape, strip_tags
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from modeltranslation.utils import build_localized_fieldname

from core.all_messages import all_messages
from core.i18n import language_choices, language_codes, translations_of
from utils.functions import clean_html

TEXT = "text"
RICH_TEXT = "rich_text"


@dataclass(frozen=True)
class TranslatedField:
    """A translated model field the wizard asks for in every chosen language."""

    name: str
    label: Promise
    kind: str = TEXT
    max_length: int | None = None


@dataclass(frozen=True)
class WizardError:
    step: int
    step_title: str
    message: str
    step_key: str

    def __str__(self) -> str:
        return gettext("Schritt %(step)s (%(title)s): %(message)s") % {
            "step": self.step,
            "title": self.step_title,
            "message": self.message,
        }


@dataclass(frozen=True)
class WizardStep:
    number: int | None
    title: str
    kind: str  # "languages", "translation" or "details"
    form: forms.Form
    language: dict | None = None

    @property
    def key(self) -> str:
        """Stable identifier of the step (its HTML id is ``wizard-step-<key>``)."""
        return self.language["code"] if self.language else self.kind


def _with_terms_link(confirmation: Promise) -> SafeString:
    return mark_safe(str(confirmation) % {"url": escape(reverse("nutzungsbedingungen"))})  # noqa: S308 (url escaped)


def terms_confirmation_field(confirmation: Promise) -> forms.BooleanField:
    """Required checkbox "I confirm ... <a href=%(url)s>terms of use</a> ..." for a details form."""
    return forms.BooleanField(
        label=lazy(_with_terms_link, SafeString)(confirmation),
        error_messages={"required": all_messages["not_is_truth"]},
    )


class LanguageSelectionForm(forms.Form):
    languages = forms.MultipleChoiceField(
        label=_("Sprachen"),
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": _("Wähle mindestens eine Sprache aus.")},
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["languages"].choices = [(language["code"], language["name"]) for language in language_choices()]


class TranslationForm(forms.Form):
    """The translated fields of one language; they are only required when that language was chosen."""

    def __init__(self, translated_fields: Sequence[TranslatedField], *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in translated_fields:
            self.fields[field.name] = _build_form_field(field)

    def clean(self):
        cleaned_data = super().clean()
        for name, field in self.fields.items():
            if name in self.errors:  # e.g. too long: one message per field is enough
                continue
            value = cleaned_data.get(name)
            if isinstance(value, str):
                value = value.strip()
                cleaned_data[name] = clean_html(value) if _is_rich_text(field) else value
            if not _has_text(cleaned_data.get(name), field):
                self.add_error(name, field.error_messages["required"])
        return cleaned_data


def _build_form_field(field: TranslatedField) -> forms.CharField:
    if field.kind == RICH_TEXT:
        widget = forms.HiddenInput(attrs={"data-rich-text": "true"})
    else:
        widget = forms.TextInput(attrs={"maxlength": field.max_length} if field.max_length else {})
    form_field = forms.CharField(label=field.label, max_length=field.max_length, required=False, widget=widget)
    form_field.rich_text = field.kind == RICH_TEXT  # read by templates/content_wizard/field.html
    return form_field


def _is_rich_text(field: forms.Field) -> bool:
    return getattr(field, "rich_text", False)


def _has_text(value: str | None, field: forms.Field) -> bool:
    """Rich text counts as empty when it has no visible characters (an empty editor submits ``<p><br></p>``)."""
    if not value:
        return False
    if _is_rich_text(field):
        return bool(strip_tags(value).replace("\xa0", " ").strip())
    return True


def _error_label(field: forms.Field | None) -> str:
    """Field name put in front of an error; checkboxes have a whole sentence as label, their message suffices."""
    if field is None or isinstance(field, forms.BooleanField):
        return ""
    return str(field.label)


class ContentWizard:
    """Bundles the language choice, one translation form per language and the details form."""

    def __init__(
        self,
        translated_fields: Sequence[TranslatedField],
        details_form: forms.Form,
        data: Mapping | None = None,
        *,
        initial_translations: Mapping[str, Mapping[str, str]] | None = None,
        initial_languages: Sequence[str] = (),
    ):
        self.translated_fields = tuple(translated_fields)
        self.details_form = details_form
        self.language_form = LanguageSelectionForm(data, initial={"languages": list(initial_languages)})
        initial_translations = initial_translations or {}
        self.translation_forms = {
            code: TranslationForm(self.translated_fields, data, prefix=code, initial=initial_translations.get(code, {}))
            for code in language_codes()
        }

    # ---- creation ---------------------------------------------------------------------------------------------------

    @classmethod
    def for_new(cls, translated_fields, details_form, data=None):
        """Empty wizard for new content; the visitor's current language is preselected."""
        return cls(translated_fields, details_form, data, initial_languages=[translation.get_language()])

    @classmethod
    def for_content(cls, translated_fields, details_form, instance=None, data=None):
        """Wizard to edit ``instance``, or to create new content when ``instance`` is None."""
        if instance is None:
            return cls.for_new(translated_fields, details_form, data)
        return cls.for_instance(translated_fields, details_form, instance, data)

    @classmethod
    def for_instance(cls, translated_fields, details_form, instance, data=None):
        """Wizard prefilled with every translation stored on ``instance``; its languages are preselected."""
        initial = {code: {} for code in language_codes()}
        for field in translated_fields:
            for code, value in translations_of(instance, field.name).items():
                initial[code][field.name] = value
        languages = [code for code, values in initial.items() if values]
        return cls(translated_fields, details_form, data, initial_translations=initial, initial_languages=languages)

    # ---- validation ---------------------------------------------------------------------------------------------

    @property
    def selected_languages(self) -> list[str]:
        if not self.language_form.is_bound:
            return list(self.language_form.initial.get("languages", []))
        if self.language_form.is_valid():
            return self.language_form.cleaned_data["languages"]
        return []

    def is_valid(self) -> bool:
        results = [self.language_form.is_valid(), self.details_form.is_valid()]
        results += [self.translation_forms[code].is_valid() for code in self.selected_languages]
        return all(results)

    @property
    def errors(self) -> list[WizardError]:
        """Every error with the number and title of its step, in step order."""
        errors = []
        for step in self.steps:
            if step.number is None:
                continue
            for field_name, messages in step.form.errors.items():
                label = _error_label(step.form.fields.get(field_name))
                for message in messages:
                    text = f"{label}: {message}" if label else message
                    errors.append(WizardError(step.number, step.title, text, step.key))
        return errors

    @property
    def first_error_step(self) -> str:
        """Key of the step the browser opens first: the first one with an error, else the language choice."""
        errors = self.errors
        return errors[0].step_key if errors else "languages"

    # ---- steps --------------------------------------------------------------------------------------------------

    @property
    def steps(self) -> list[WizardStep]:
        """All steps; language steps that are not chosen have no number (the browser hides them)."""
        selected = set(self.selected_languages)
        steps = [WizardStep(1, str(_("Sprachen")), "languages", self.language_form)]
        number = 1
        for language in language_choices():
            is_selected = language["code"] in selected
            number += is_selected
            steps.append(
                WizardStep(
                    number if is_selected else None,
                    language["name"],
                    "translation",
                    self.translation_forms[language["code"]],
                    language,
                )
            )
        steps.append(WizardStep(number + 1, str(_("Details")), "details", self.details_form))
        return steps

    # ---- result -------------------------------------------------------------------------------------------------

    def save_translations(self, instance) -> None:
        """Write the chosen languages' texts onto ``instance``; languages that are not chosen are cleared."""
        selected = set(self.selected_languages)
        for code, form in self.translation_forms.items():
            for field in self.translated_fields:
                value = form.cleaned_data.get(field.name) if code in selected else None
                setattr(instance, build_localized_fieldname(field.name, code), value or None)

    def translation(self, code: str) -> dict[str, str]:
        """Cleaned values of one chosen language."""
        return dict(self.translation_forms[code].cleaned_data)
