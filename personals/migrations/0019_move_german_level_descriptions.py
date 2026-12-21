"""Data migration: the base column of levels held the German description; copy it into the new ``description_de`` column.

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


class Migration(migrations.Migration):
    dependencies = [
        ("personals", "0018_level_description_de_usererweitert_time_zone_and_more"),
    ]

    operations = [
        reversible(
            move_base_into_language("personals", "Level", ("description",), GERMAN_ONLY, fixed_language("de")),
            fill_missing_translations_from_base("personals", "Level", ("description",), LANGUAGES),
        ),
    ]
