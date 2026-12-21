"""Data migration: fill the base column of notifications from their German/English columns.

Reversible; see core/translation_migrations.py. The language codes are the ones configured when it was written.
"""

from django.db import migrations

from core.translation_migrations import fill_base_from_translations, fill_missing_translations_from_base, reversible

LANGUAGES = ("en", "de")
FALLBACK_ORDER = ("en", "de")

FIELDS = ("benachrichtigung",)


class Migration(migrations.Migration):
    dependencies = [
        ("home", "0008_benachrichtigung_benachrichtigung_and_more"),
    ]

    operations = [
        reversible(
            fill_base_from_translations("home", "Benachrichtigung", FIELDS, FALLBACK_ORDER),
            fill_missing_translations_from_base("home", "Benachrichtigung", FIELDS, LANGUAGES),
        ),
    ]
