"""Data migration: newsletters whose translation columns are all empty get the base text as German.

Reversible; see core/translation_migrations.py. The language codes are the ones configured when it was written.
"""

from django.db import migrations

from core.translation_migrations import fixed_language, move_base_into_language, noop, reversible

LANGUAGES = ("en", "de")


class Migration(migrations.Migration):
    dependencies = [
        ("newsletter", "0002_newsletter_content_de_newsletter_content_en_and_more"),
    ]

    operations = [
        reversible(
            move_base_into_language("newsletter", "Newsletter", ("title", "content"), LANGUAGES, fixed_language("de")),
            noop,
        ),
    ]
