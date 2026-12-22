"""Searching and sorting querysets by translated fields (registered in a ``translation.py``).

A plain ``filter(title__icontains=...)`` only looks at the active language's column and ``order_by("title")`` only
sorts by it, so content that exists in other languages would be missed or sorted as empty. These helpers search every
language and sort by the text the visitor actually sees (active language, then the configured fallback chain).
"""

from __future__ import annotations

from functools import reduce
from operator import or_

from django.db.models import Q, QuerySet, TextField, Value
from django.db.models.functions import Coalesce, NullIf
from django.utils import translation
from modeltranslation.manager import get_translatable_fields_for_model
from modeltranslation.utils import build_localized_fieldname, resolution_order

from core.i18n import language_codes


def is_translated(model, field: str) -> bool:
    return field in (get_translatable_fields_for_model(model) or ())


def contains(queryset: QuerySet, field: str, keyword: str) -> QuerySet:
    """Rows whose ``field`` contains ``keyword`` (case-insensitive) in any language."""
    if not is_translated(queryset.model, field):
        return queryset.filter(**{f"{field}__icontains": keyword})
    columns = [build_localized_fieldname(field, code) for code in language_codes()]
    return queryset.filter(reduce(or_, (Q(**{f"{column}__icontains": keyword}) for column in columns)))


def displayed_value(field: str) -> Coalesce:
    """Expression for the value of a translated ``field`` shown in the active language (with fallbacks)."""
    columns = [build_localized_fieldname(field, code) for code in resolution_order(translation.get_language())]
    values = [NullIf(column, Value(""), output_field=TextField()) for column in columns]
    return Coalesce(*values, Value(""), output_field=TextField())


def order_by(queryset: QuerySet, field: str, *more: str) -> QuerySet:
    """``queryset.order_by(field, *more)``, where a translated ``field`` sorts by its displayed value."""
    if not is_translated(queryset.model, field.lstrip("-")):
        return queryset.order_by(field, *more)
    descending = field.startswith("-")
    alias = f"displayed_{field.lstrip('-')}"
    expression = displayed_value(field.lstrip("-"))
    return queryset.alias(**{alias: expression}).order_by(f"-{alias}" if descending else alias, *more)
