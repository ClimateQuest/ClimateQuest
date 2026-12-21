"""Data migration: the base columns of actions and categories held the German text; copy it into the new ``_de`` columns.

Reversible; see core/translation_migrations.py. The language codes are the ones configured when it was written.
"""

from django.db import migrations

from core.translation_migrations import (
    fill_missing_translations_from_base,
    fixed_language,
    move_base_into_language,
    reversible,
)

LANGUAGES = ("en", "de")
GERMAN_ONLY = ("de",)
ACTION_FIELDS = ("name", "mengeBeschreibung", "mengeBeschreibungSingular", "anmerkung", "source")


class Migration(migrations.Migration):
    dependencies = [
        ("aktionen", "0018_aktionenliste_anmerkung_de_and_more"),
    ]

    operations = [
        reversible(
            move_base_into_language("aktionen", "AktionenListe", ACTION_FIELDS, GERMAN_ONLY, fixed_language("de")),
            fill_missing_translations_from_base("aktionen", "AktionenListe", ACTION_FIELDS, LANGUAGES),
        ),
        reversible(
            move_base_into_language("aktionen", "Category", ("name",), GERMAN_ONLY, fixed_language("de")),
            fill_missing_translations_from_base("aktionen", "Category", ("name",), LANGUAGES),
        ),
    ]
