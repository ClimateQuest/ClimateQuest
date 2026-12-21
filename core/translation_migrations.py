"""Building blocks for the data migrations that move content into django-modeltranslation columns.

Migrations must keep behaving the same forever, so nothing here reads ``settings.LANGUAGES``: every migration
passes the language codes that existed when it was written. Do not change the behaviour of these functions.

Naming: ``field`` is the translated field (``title``), ``title_de``/``title_en`` are its translation columns and
``title`` itself is the base column that modeltranslation keeps in sync with the shown value.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from django.db.migrations.operations.special import RunPython


def column(field: str, language: str) -> str:
    return f"{field}_{language}"


def first_filled(row, field: str, languages: Sequence[str]) -> str | None:
    """Value of the first non-empty translation column of ``field`` in ``languages`` order."""
    return next((value for language in languages if (value := getattr(row, column(field, language)))), None)


def _save(row, changed_columns: list[str]) -> None:
    if changed_columns:
        row.save(update_fields=changed_columns)


def _rows(apps, app_label: str, model_name: str):
    return apps.get_model(app_label, model_name).objects.order_by("pk").iterator()


def fill_base_from_translations(app_label, model_name, fields, fallback_order):
    """Forward step for models that had hand-made ``_de``/``_en`` columns: fill the new base column."""

    def forward(apps, schema_editor):
        for row in _rows(apps, app_label, model_name):
            for field in fields:
                setattr(row, field, first_filled(row, field, fallback_order) or "")
            _save(row, list(fields))

    return forward


def fill_missing_translations_from_base(app_label, model_name, fields, languages):
    """Backward step: the old code needs every language column filled, so empty ones get the base value."""

    def backward(apps, schema_editor):
        for row in _rows(apps, app_label, model_name):
            changed = []
            for field in fields:
                for language in languages:
                    if getattr(row, column(field, language)) is None:
                        setattr(row, column(field, language), getattr(row, field))
                        changed.append(column(field, language))
            _save(row, changed)

    return backward


def move_base_into_language(app_label, model_name, fields, languages, language_of: Callable[[object], str]):
    """Forward step for content stored in the base column only: copy it into the column of its language.

    Rows that already have a value in any translation column of a field are left alone, as are empty values
    (stored as NULL so that unique columns never clash on empty strings).
    """

    def forward(apps, schema_editor):
        for row in _rows(apps, app_label, model_name):
            language = language_of(row)
            changed = []
            for field in fields:
                value = getattr(row, field)
                if value and first_filled(row, field, languages) is None:
                    setattr(row, column(field, language), value)
                    changed.append(column(field, language))
            _save(row, changed)

    return forward


def restore_base_from_translations(app_label, model_name, fields, preferred_order):
    """Backward step for single-language content: the base column gets the best available translation."""

    def backward(apps, schema_editor):
        for row in _rows(apps, app_label, model_name):
            changed = []
            for field in fields:
                value = first_filled(row, field, preferred_order)
                if value and value != getattr(row, field):
                    setattr(row, field, value)
                    changed.append(field)
            _save(row, changed)

    return backward


def creator_language(languages: Sequence[str], default: str) -> Callable[[object], str]:
    """Language of a row = profile language of its creator, if that is one of ``languages``."""

    def language_of(row) -> str:
        profile = getattr(row.creator, "usererweitert", None)
        language = getattr(profile, "lang", None)
        return language if language in languages else default

    return language_of


def fixed_language(language: str) -> Callable[[object], str]:
    return lambda _row: language


def reversible(forward, backward) -> RunPython:
    return RunPython(forward, backward, elidable=False)


def noop(apps, schema_editor) -> None:
    """Explicit no-op backward step (the forward step only filled columns that keep existing afterwards)."""
