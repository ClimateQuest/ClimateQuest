"""Data migration: events were single-language; store each one in its creator's language.

Reversible; see core/translation_migrations.py. The language codes are the ones configured when it was written.
"""

from django.db import migrations

from core.translation_migrations import (
    creator_language,
    move_base_into_language,
    restore_base_from_translations,
    reversible,
)

LANGUAGES = ("en", "de")
# Backward: the single column gets the German text if there is one (the site's main language), else any.
PREFERRED_ORDER = ("de", "en")


class Migration(migrations.Migration):
    dependencies = [
        ("personals", "0018_level_description_de_usererweitert_time_zone_and_more"),
        ("events", "0004_event_description_de_event_description_en_and_more"),
    ]

    operations = [
        reversible(
            move_base_into_language(
                "events", "Event", ("name", "description"), LANGUAGES, creator_language(LANGUAGES, "de")
            ),
            restore_base_from_translations("events", "Event", ("name", "description"), PREFERRED_ORDER),
        ),
    ]
