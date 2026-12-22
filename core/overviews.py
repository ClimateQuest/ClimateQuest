"""Shared pieces of the content overviews (articles, petitions, events, forum): sort options and category filter."""

from __future__ import annotations

from collections.abc import Mapping

from utils.functions import parse_id


def order_options(user, public: Mapping[str, object], personal: Mapping[str, object]) -> dict[str, object]:
    """``{value: label}`` of the sort options a visitor may choose; ``personal`` ones need an account."""
    return {**public, **personal} if user.is_authenticated else dict(public)


def order_label(ordered_by: str | None, public: Mapping[str, object], personal: Mapping[str, object]) -> object:
    """Translated label of a sort option (the first public option for unknown values)."""
    options = {**public, **personal}
    return options.get(ordered_by) or next(iter(public.values()))


def selected_category(category_model, post: Mapping[str, str]):
    """The category chosen in the overview filter (by id), or None for "all categories"."""
    return category_model.objects.filter(id=parse_id(post.get("category"))).first()
