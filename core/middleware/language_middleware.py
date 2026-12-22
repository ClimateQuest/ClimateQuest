from __future__ import annotations

import logging
import re
from functools import cache

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.core.exceptions import ObjectDoesNotExist
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.utils import translation
from django.utils.cache import patch_vary_headers
from django.utils.translation.trans_real import parse_accept_lang_header

from core.i18n import is_supported_language, language_codes

logger = logging.getLogger(__name__)

# Addresses that crawlers, app stores, browsers and scripts call without a language prefix. They must answer
# directly: Apple (AASA), Android (assetlinks) and service workers reject redirects, robots.txt/sitemap.xml
# are expected at the root, and a redirect turns the web-push POST into a GET that the view rejects.
LANGUAGE_NEUTRAL_PATHS: tuple[str, ...] = (
    "/robots.txt",
    "/llms.txt",
    "/sitemap.xml",
    "/sw.js",
    "/apple-app-site-association",
    "/.well-known/",
    "/webpush/",
)
EXCLUDED_PATH_PREFIXES: tuple[str, ...] = (
    *(prefix for prefix in (settings.STATIC_URL, settings.MEDIA_URL) if prefix),
    *LANGUAGE_NEUTRAL_PATHS,
)


@cache
def language_prefix_pattern(codes: tuple[str, ...]) -> re.Pattern[str]:
    """``/<code>/...`` for the given codes; longer codes first so that ``zh-hans`` wins over ``zh``."""
    alternatives = "|".join(re.escape(code) for code in sorted(codes, key=len, reverse=True))
    return re.compile(rf"^/({alternatives})(/.*|$)")


class LanguageFallbackMiddleware:
    """Enforces a ``/<language>/`` URL prefix for every configured language and activates that language."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if is_excluded_path(request.path_info):
            return self.get_response(request)

        language_code = get_language_code_from_path(request.path_info)
        if language_code is None:
            target_language_code = resolve_target_language_code(request)
            return build_redirect_with_language_prefix(request, target_language_code)

        request.path_info = strip_language_prefix(request.path_info, language_code)
        translation.activate(language_code)
        request.LANGUAGE_CODE = language_code

        response = self.get_response(request)
        response.headers.setdefault("Content-Language", language_code)
        return response


def is_excluded_path(path_info: str) -> bool:
    """Static files, media and the language-neutral files above do not get a language prefix."""
    return any(path_info.startswith(prefix) for prefix in EXCLUDED_PATH_PREFIXES)


def get_language_code_from_path(path_info: str) -> str | None:
    match = language_prefix_pattern(tuple(language_codes())).match(path_info)
    if match is None:
        return None
    return match.group(1)


def strip_language_prefix(path_info: str, language_code: str) -> str:
    stripped_path = path_info[len(language_code) + 1 :]
    return stripped_path or "/"


def build_redirect_with_language_prefix(request: HttpRequest, language_code: str) -> HttpResponseRedirect:
    query_string = request.META.get("QUERY_STRING", "")
    query_suffix = f"?{query_string}" if query_string else ""
    response = HttpResponseRedirect(f"/{language_code}{request.path_info}{query_suffix}")
    # The target depends on the browser language and the logged-in user: caches must not share it.
    patch_vary_headers(response, ("Accept-Language", "Cookie"))
    return response


def resolve_target_language_code(request: HttpRequest) -> str:
    if request.user.is_authenticated:
        return resolve_user_language_code(request.user)
    return resolve_browser_language_code(request.META.get("HTTP_ACCEPT_LANGUAGE", ""))


def resolve_user_language_code(user: AbstractBaseUser | AnonymousUser) -> str:
    try:
        language_code = user.usererweitert.lang
    except (ObjectDoesNotExist, AttributeError):
        logger.exception("Sprachpräferenz für User %s konnte nicht gelesen werden.", user.pk)
        return settings.FALLBACK_LANGUAGE_CODE
    return supported_variant(language_code) or settings.FALLBACK_LANGUAGE_CODE


def resolve_browser_language_code(accept_language_header: str) -> str:
    """Best configured language the browser asks for (by ``q`` value), else the fallback language."""
    for accepted_code, _quality in parse_accept_lang_header(accept_language_header):
        if (language_code := supported_variant(accepted_code)) is not None:
            return language_code
    return settings.FALLBACK_LANGUAGE_CODE


def supported_variant(language_code: str | None) -> str | None:
    """The configured language matching ``language_code`` exactly or by its base (``de-AT`` -> ``de``)."""
    if not language_code or language_code == "*":
        return None
    candidate = language_code.lower()
    if is_supported_language(candidate):
        return candidate
    base_code = candidate.split("-")[0]
    return base_code if is_supported_language(base_code) else None
