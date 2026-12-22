"""``makemessages`` that also creates catalogs for languages that were just added to ``settings.LANGUAGES``.

Django's ``makemessages --all`` only updates catalogs that already exist on disk, so a new language would never get
one. With ``--all`` this command adds every configured language except the source language of the message ids
(``settings.LANGUAGE_CODE``) and always skips third-party and generated code.
"""

from django.conf import settings
from django.core.management.commands import makemessages
from django.utils.translation import to_locale

from core.i18n import language_codes

IGNORED_PATHS = ("venv/*", "static/libraries/*", "staticfiles/*", ".test-static/*", "node_modules/*", "*.min.js")


def target_locales() -> list[str]:
    """Locale names (``pt_BR``) of every configured language that needs a catalog."""
    return [to_locale(code) for code in language_codes() if code != settings.LANGUAGE_CODE]


class Command(makemessages.Command):
    def handle(self, *args, **options):
        options["ignore_patterns"] = [*(options.get("ignore_patterns") or []), *IGNORED_PATHS]
        if options.get("all"):
            options["all"] = False
            options["locale"] = sorted({*(options.get("locale") or []), *target_locales(), *self.existing_locales()})
        return super().handle(*args, **options)

    def existing_locales(self) -> list[str]:
        """Locales that already have a catalog in the project's ``locale`` folder (kept up to date as before)."""
        return [path.name for locale_path in settings.LOCALE_PATHS for path in locale_path.iterdir() if path.is_dir()]
