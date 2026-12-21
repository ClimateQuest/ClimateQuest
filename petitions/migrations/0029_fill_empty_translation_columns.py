"""Data migration: petitions, updates and categories whose translation columns are all empty get the base text in their language.

Reversible; see core/translation_migrations.py. The language codes are the ones configured when it was written.
"""

from django.db import migrations

from core.translation_migrations import (
    creator_language,
    fixed_language,
    move_base_into_language,
    noop,
    restore_base_from_translations,
    reversible,
)

LANGUAGES = ("en", "de")
PREFERRED_ORDER = ("de", "en")


class Migration(migrations.Migration):
    dependencies = [
        ("petitions", "0028_category_title_de_category_title_en"),
        ("personals", "0019_move_german_level_descriptions"),
    ]

    operations = [
        reversible(
            move_base_into_language(
                "petitions", "Petition", ("title", "content"), LANGUAGES, creator_language(LANGUAGES, "de")
            ),
            noop,
        ),
        reversible(
            move_base_into_language("petitions", "Update", ("title", "content"), LANGUAGES, fixed_language("de")), noop
        ),
        reversible(
            move_base_into_language("petitions", "Category", ("title",), LANGUAGES, fixed_language("de")),
            restore_base_from_translations("petitions", "Category", ("title",), PREFERRED_ORDER),
        ),
    ]
