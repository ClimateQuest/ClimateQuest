"""Data migration: fill the new base columns of articles from their German/English columns.

Reversible; see core/translation_migrations.py. The language codes are the ones configured when it was written.
"""

from django.db import migrations

from core.translation_migrations import fill_base_from_translations, fill_missing_translations_from_base, reversible

LANGUAGES = ("en", "de")
FALLBACK_ORDER = ("en", "de")

FIELDS = ("name", "content")


class Migration(migrations.Migration):
    dependencies = [
        ("artikel", "0013_artikel_content_artikel_name_and_more"),
    ]

    operations = [
        reversible(
            fill_base_from_translations("artikel", "Artikel", FIELDS, FALLBACK_ORDER),
            fill_missing_translations_from_base("artikel", "Artikel", FIELDS, LANGUAGES),
        ),
    ]
