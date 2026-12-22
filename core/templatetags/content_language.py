"""Template helpers for translated content: the language a text is shown in and the "fallback" notice.

Usage::

    <article lang="{{ petition|shown_language:'content' }}">...</article>
    {% fallback_notice petition "content" %}
"""

from django import template
from django.utils import translation

from core.i18n import displayed_language, language_name

register = template.Library()


@register.filter
def shown_language(instance, field: str) -> str:
    """Code of the language ``field`` of ``instance`` is displayed in (for the ``lang`` attribute)."""
    return displayed_language(instance, field) or translation.get_language()


@register.inclusion_tag("content_wizard/fallback_notice.html")
def fallback_notice(instance, field: str) -> dict:
    """Notice shown when ``field`` is not available in the active language and another language is shown instead."""
    shown = displayed_language(instance, field)
    is_fallback = shown is not None and shown != translation.get_language()
    return {"is_fallback": is_fallback, "language": language_name(shown) if is_fallback else ""}
