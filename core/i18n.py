"""Single source of truth for the languages of the app.

Everything here is derived from ``settings.LANGUAGES``; no other module may list language codes. Adding a language
therefore only needs a new ``LANGUAGES`` entry (plus migrations for the new content columns and translated catalogs).
"""

from __future__ import annotations

import zoneinfo
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from functools import cache

from django.conf import settings
from django.utils import formats, timezone, translation
from django.utils.functional import Promise, lazy
from django.utils.html import escape
from modeltranslation.utils import build_localized_fieldname, resolution_order


def language_codes() -> list[str]:
    """Codes of all configured languages, in ``settings.LANGUAGES`` order."""
    return [code for code, _name in settings.LANGUAGES]


def is_supported_language(code: str | None) -> bool:
    return code in language_codes()


def content_fallback_order() -> tuple[str, ...]:
    """Fallback chain for content in every language: the fallback language first, then all others."""
    return tuple(dict.fromkeys([settings.FALLBACK_LANGUAGE_CODE, *language_codes()]))


def language_choices() -> list[dict[str, object]]:
    """``code``, ``name`` (in that language), ``label`` (in the active language) and ``bidi`` of every language."""
    return [
        {"code": code, "name": info["name_local"], "label": info["name_translated"], "bidi": info["bidi"]}
        for code in language_codes()
        for info in [translation.get_language_info(code)]
    ]


def language_name(code: str) -> str:
    """Name of a language in the active language (e.g. "Englisch" while German is active)."""
    return translation.get_language_info(code)["name_translated"]


def localized_field_names(field: str) -> list[str]:
    """Database columns of a translated field, e.g. ``title`` -> ``["title_en", "title_de"]``."""
    return [build_localized_fieldname(field, code) for code in language_codes()]


def translations_of(instance: object, field: str) -> dict[str, str]:
    """``{code: value}`` of all non-empty translations of ``field`` stored on ``instance``."""
    values = {code: getattr(instance, build_localized_fieldname(field, code), None) for code in language_codes()}
    return {code: value for code, value in values.items() if value}


def displayed_language(instance: object, field: str) -> str | None:
    """Language whose value is shown for ``field`` under the active language and the configured fallback chain."""
    available = translations_of(instance, field)
    return next((code for code in resolution_order(translation.get_language()) if code in available), None)


def render_in_every_language(message: object) -> dict[str, str]:
    """``{code: str(message)}`` with every language activated in turn (for lazy, translatable messages)."""
    rendered = {}
    for code in language_codes():
        with translation.override(code):
            rendered[code] = str(message)
    return rendered


LocalizedText = Promise | Mapping[str, str]
"""A lazy translatable text, or texts that already exist per language (``{"en": "...", "de": "..."}``)."""


def as_translations(text: LocalizedText) -> dict[str, str]:
    """``{code: text}`` for every configured language that has a (non-empty) text."""
    if isinstance(text, Mapping):
        return {code: value for code, value in text.items() if is_supported_language(code) and value}
    return render_in_every_language(text)


def in_active_language(translations: Mapping[str, str]) -> str:
    """The text of ``{code: text}`` for the active language, following the configured fallback chain."""
    return next(
        (translations[code] for code in resolution_order(translation.get_language()) if translations.get(code)), ""
    )


def posted_translations(post: Mapping[str, str], prefix: str) -> dict[str, str]:
    """Non-empty ``<prefix>_<code>`` form values of every configured language as ``{code: stripped text}``."""
    values = {code: (post.get(f"{prefix}_{code}") or "").strip() for code in language_codes()}
    return {code: value for code, value in values.items() if value}


def assign_translations(instance: object, field: str, text: LocalizedText, max_length: int | None = None) -> None:
    """Set every translation column of ``field`` on ``instance`` from ``text`` (optionally shortened)."""
    for code, value in as_translations(text).items():
        setattr(instance, build_localized_fieldname(field, code), value[:max_length])


def _short_date(value) -> str:
    return formats.date_format(value, "SHORT_DATE_FORMAT")


localized_short_date = lazy(_short_date, str)
"""Lazy date in the short format of whatever language is active when it is rendered."""


def _translation(instance: object, field: str) -> str:
    return getattr(instance, field)


translated_value = lazy(_translation, str)
"""Lazy value of a translated model field in whatever language is active when it is rendered (with fallbacks)."""


def _escaped_translation(instance: object, field: str) -> str:
    return escape(getattr(instance, field))


escaped_translation = lazy(_escaped_translation, str)
"""Lazy, HTML-escaped value of a translated model field in whatever language is active when it is rendered."""


def user_language(user) -> str:
    """Preferred language of ``user`` (a supported one), falling back to the default language."""
    profile = getattr(user, "usererweitert", None)
    code = getattr(profile, "lang", None)
    return code if is_supported_language(code) else settings.LANGUAGE_CODE


def user_time_zone(user) -> zoneinfo.ZoneInfo:
    """Time zone of ``user`` or the site's default time zone."""
    profile = getattr(user, "usererweitert", None)
    return parse_time_zone(getattr(profile, "time_zone", "")) or zoneinfo.ZoneInfo(settings.TIME_ZONE)


def parse_time_zone(name: str | None) -> zoneinfo.ZoneInfo | None:
    """The time zone called ``name`` (an IANA name such as ``Europe/Berlin``), or None if it does not exist."""
    if not name:
        return None
    try:
        return zoneinfo.ZoneInfo(name)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        return None


@cache
def available_time_zones() -> list[str]:
    """Sorted IANA names of all time zones the server knows."""
    return sorted(zoneinfo.available_timezones())


@contextmanager
def recipient_locale(user) -> Iterator[None]:
    """Render everything inside in the language and time zone of ``user`` (mails, push messages)."""
    with translation.override(user_language(user)), timezone.override(user_time_zone(user)):
        yield
