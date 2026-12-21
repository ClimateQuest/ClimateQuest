"""Data migration: fill the base columns of hall of fame entries and data from their German/English columns.

Reversible; see core/translation_migrations.py. The language codes are the ones configured when it was written.
"""

from django.db import migrations

from core.translation_migrations import fill_base_from_translations, fill_missing_translations_from_base, reversible

LANGUAGES = ("en", "de")
FALLBACK_ORDER = ("en", "de")


class Migration(migrations.Migration):
    dependencies = [
        ("hall_of_fame", "0006_halloffamedata_to_do_halloffameentry_description_and_more"),
    ]

    operations = [
        reversible(
            fill_base_from_translations("hall_of_fame", "HallOfFameEntry", ("description",), FALLBACK_ORDER),
            fill_missing_translations_from_base("hall_of_fame", "HallOfFameEntry", ("description",), LANGUAGES),
        ),
        reversible(
            fill_base_from_translations("hall_of_fame", "HallOfFameData", ("to_do",), FALLBACK_ORDER),
            fill_missing_translations_from_base("hall_of_fame", "HallOfFameData", ("to_do",), LANGUAGES),
        ),
    ]
