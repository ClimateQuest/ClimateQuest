"""Unit tests of the reusable multi-language wizard and the shared overview helpers."""

import pytest
from django import forms
from django.contrib.auth.models import AnonymousUser
from django.utils import translation
from django.utils.functional import lazy

from artikel.models import Artikel
from artikel.models import Category as ArtikelCategory
from core.content_wizard import (
    RICH_TEXT,
    ContentWizard,
    TranslatedField,
    WizardError,
    terms_confirmation_field,
)
from core.overviews import order_label, order_options, selected_category
from tests.wizard_helpers import wizard_data

FIELDS = (TranslatedField("name", "Name", max_length=5), TranslatedField("content", "Inhalt", RICH_TEXT))
PUBLIC = {"Name": "Name", "Likes": "Likes"}
PERSONAL = {"mine": "Mine"}


class DetailsForm(forms.Form):
    note = forms.CharField(required=False)


def wizard(data=None, **kwargs) -> ContentWizard:
    return ContentWizard(FIELDS, DetailsForm(data), data, **kwargs)


def test_new_content_preselects_the_visitors_language():
    with translation.override("en"):
        assert ContentWizard.for_new(FIELDS, DetailsForm()).selected_languages == ["en"]


def test_steps_number_only_the_chosen_languages_in_settings_order():
    steps = wizard(wizard_data({"de": {"name": "a", "content": "<p>b</p>"}})).steps
    assert [(step.key, step.number) for step in steps] == [("languages", 1), ("en", None), ("de", 2), ("details", 3)]
    assert [step.kind for step in steps] == ["languages", "translation", "translation", "details"]


def test_valid_wizard_stores_chosen_and_clears_other_languages(user):
    data = wizard_data({"en": {"name": " Hi ", "content": "<p>x</p><iframe>y</iframe>"}})
    content_wizard = wizard(data)
    assert content_wizard.is_valid() and content_wizard.errors == []
    assert content_wizard.first_error_step == "languages"
    artikel = Artikel(name_de="alt", content_de="alt")
    content_wizard.save_translations(artikel)
    assert (artikel.name_en, artikel.content_en) == ("Hi", "<p>x</p>y")
    assert (artikel.name_de, artikel.content_de) == (None, None)


@pytest.mark.parametrize("content", ["", "<p><br></p>", "<p>&nbsp; </p>", "<p>\xa0</p>", "<iframe></iframe>"])
def test_rich_text_without_visible_characters_is_missing(content):
    content_wizard = wizard(wizard_data({"de": {"name": "a", "content": content}}))
    assert not content_wizard.is_valid()
    assert [(error.step_key, error.message) for error in content_wizard.errors] == [
        ("de", "Inhalt: Dieses Feld ist zwingend erforderlich.")
    ]


def test_too_long_text_reports_one_error():
    content_wizard = wizard(wizard_data({"de": {"name": "123456", "content": "<p>x</p>"}}))
    assert not content_wizard.is_valid()
    assert len(content_wizard.errors) == 1 and content_wizard.first_error_step == "de"


def test_unknown_language_is_rejected():
    content_wizard = wizard({"languages": ["xx"]})
    assert not content_wizard.is_valid()
    assert content_wizard.errors[0].step_key == "languages"
    assert content_wizard.selected_languages == []


def test_error_message_names_step_and_language():
    assert str(WizardError(3, "Deutsch", "Name: fehlt", "de")) == "Schritt 3 (Deutsch): Name: fehlt"


def test_edit_wizard_is_prefilled_with_every_stored_language(user):
    category = ArtikelCategory.objects.create(title_de="K")
    artikel = Artikel.objects.create(name_en="Hi", content_en="<p>en</p>", creator=user, category=category)
    content_wizard = ContentWizard.for_instance(FIELDS, DetailsForm(), artikel)
    assert content_wizard.selected_languages == ["en"]
    assert content_wizard.translation_forms["en"].initial == {"name": "Hi", "content": "<p>en</p>"}
    assert content_wizard.translation_forms["de"].initial == {}


def test_terms_checkbox_links_the_terms_of_use():
    field = terms_confirmation_field(lazy(str, str)('Mit den <a href="%(url)s">Bedingungen</a>.'))
    assert str(field.label) == 'Mit den <a href="/nutzungsbedingungen/">Bedingungen</a>.'
    assert field.required


def test_sort_options_for_visitors_and_members(user):
    assert order_options(AnonymousUser(), PUBLIC, PERSONAL) == PUBLIC
    assert order_options(user, PUBLIC, PERSONAL) == {**PUBLIC, **PERSONAL}
    assert order_label("mine", PUBLIC, PERSONAL) == "Mine"
    assert order_label(None, PUBLIC, PERSONAL) == "Name"


@pytest.mark.parametrize("raw", ["", "Alle", "-1", "999"])
def test_unknown_categories_mean_all_categories(db, raw):
    assert selected_category(ArtikelCategory, {"category": raw}) is None


def test_category_is_selected_by_id(db):
    category = ArtikelCategory.objects.create(title_de="K")
    assert selected_category(ArtikelCategory, {"category": str(category.pk)}) == category
