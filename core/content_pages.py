"""Public detail pages of user content: readable addresses and plain-text descriptions for search engines."""

from __future__ import annotations

import html
import re

from django.conf import settings
from django.http import HttpResponsePermanentRedirect
from django.urls import reverse
from django.utils import translation
from django.utils.html import strip_tags
from django.utils.text import Truncator, slugify

from core.context_processors import SITE_URL

# slugify() only drops the dots of umlauts and loses "ß" completely.
TRANSLITERATIONS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"})
# Tags that separate words although the HTML has no space between them.
BLOCK_BREAKS = re.compile(r"<(?:br|/p|/h[1-6]|/li|/div|/td|/th|/blockquote)\b[^>]*>", re.IGNORECASE)
MAX_SLUG_LENGTH = 80
EXCERPT_LENGTH = 155


class ContentPage:
    """Model mixin for content with its own page.

    ``detail_url_name`` is the URL pattern taking only the id; ``<name>_slug`` also takes the words of the title.
    """

    detail_url_name: str
    title_field = "title"
    text_field = "content"

    @property
    def slug(self) -> str:
        """Words of the title in the active language. Empty without Latin letters."""
        title = getattr(self, self.title_field) or ""
        return slugify(title.translate(TRANSLITERATIONS))[:MAX_SLUG_LENGTH].strip("-_")

    def get_absolute_url(self) -> str:
        slug = self.slug
        if not slug:
            return reverse(self.detail_url_name, args=[self.pk])
        return reverse(f"{self.detail_url_name}_slug", args=[self.pk, slug])

    def excerpt(self, length: int = EXCERPT_LENGTH) -> str:
        """Beginning of the text as plain text, for search results and social media previews."""
        text = html.unescape(strip_tags(BLOCK_BREAKS.sub(" ", getattr(self, self.text_field) or "")))
        return Truncator(" ".join(text.split())).chars(length)


def redirect_to_current_address(request, page: ContentPage, slug: str | None):
    """Old addresses without words and outdated titles move permanently to the current address, else None."""
    if request.method not in ("GET", "HEAD") or (slug or "") == page.slug:
        return None
    query = request.META.get("QUERY_STRING", "")
    suffix = f"?{query}" if query else ""
    return HttpResponsePermanentRedirect(f"/{request.LANGUAGE_CODE}{page.get_absolute_url()}{suffix}")


def language_urls(request, page: ContentPage) -> dict:
    """Canonical and hreflang addresses: the words in the address differ between the languages."""
    alternates = {}
    for code, _name in settings.LANGUAGES:
        with translation.override(code):
            alternates[code] = f"{SITE_URL}/{code}{page.get_absolute_url()}"
    return {
        "canonical_url": alternates[request.LANGUAGE_CODE],
        "alternate_urls": alternates,
        "x_default_url": alternates[settings.LANGUAGE_CODE],
    }
