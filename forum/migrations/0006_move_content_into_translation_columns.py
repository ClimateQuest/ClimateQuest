"""Data migration: forum posts and categories were single-language; store them in their creator's language (categories: German).

Reversible; see core/translation_migrations.py. The language codes are the ones configured when it was written.
"""

from django.db import migrations

from core.translation_migrations import (
    creator_language,
    fixed_language,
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
        ("forum", "0005_category_title_de_category_title_en_and_more"),
    ]

    operations = [
        reversible(
            move_base_into_language(
                "forum", "ForumPost", ("title", "content"), LANGUAGES, creator_language(LANGUAGES, "de")
            ),
            restore_base_from_translations("forum", "ForumPost", ("title", "content"), PREFERRED_ORDER),
        ),
        reversible(
            move_base_into_language("forum", "Category", ("title",), LANGUAGES, fixed_language("de")),
            restore_base_from_translations("forum", "Category", ("title",), PREFERRED_ORDER),
        ),
    ]
