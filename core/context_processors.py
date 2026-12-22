from django.conf import settings
from django.utils import timezone, translation
from django.utils.functional import SimpleLazyObject

from core.i18n import language_choices


def vapid_key(request):
    return {"vapid_public_key": settings.WEBPUSH_SETTINGS.get("VAPID_PUBLIC_KEY")}


def _count_notifications(user):
    from home.models import Benachrichtigung

    return Benachrichtigung.objects.filter(user=user).count()


def notification_count(request):
    """Number of notifications of the logged-in user.

    Lazy: the COUNT query only runs when a template really renders the value, and it replaces the extra
    HTTP request (with session lookup, middleware and JSON response) that every page used to send.
    """
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    return {"benachrichtigungen_count": SimpleLazyObject(lambda: _count_notifications(user))}


SITE_URL = "https://climate-quest.de"
APP_STORE_URL = "https://apps.apple.com/de/app/climatequest/id6759392266"
PLAY_STORE_URL = "https://play.google.com/store/apps/details?id=de.climate_quest.climatequest"


def seo(request):
    """Absolute addresses of the current page for canonical, hreflang and Open Graph tags.

    ``path_info`` no longer contains the language prefix (LanguageFallbackMiddleware strips it), so every
    language version is ``/<code><path_info>``. Query strings are left out: they only filter or sort a page.
    The German version is x-default, as in the sitemap (LANGUAGE_CODE).
    """
    path = getattr(request, "path_info", "/") or "/"
    language = getattr(request, "LANGUAGE_CODE", settings.LANGUAGE_CODE)
    alternates = {code: f"{SITE_URL}/{code}{path}" for code, _name in settings.LANGUAGES}
    return {
        "canonical_url": alternates.get(language, alternates[settings.LANGUAGE_CODE]),
        "alternate_urls": alternates,
        "x_default_url": alternates[settings.LANGUAGE_CODE],
        "app_store_url": APP_STORE_URL,
        "play_store_url": PLAY_STORE_URL,
    }


def i18n(request):
    """Active language, writing direction, time zone and the language list for every template."""
    bidi = translation.get_language_bidi()
    return {
        "LANGUAGE_CODE": translation.get_language(),
        "LANGUAGE_BIDI": bidi,
        "TEXT_DIRECTION": "rtl" if bidi else "ltr",
        "CURRENT_TIME_ZONE": timezone.get_current_timezone_name(),
        "TIME_ZONE_IS_DEFAULT": getattr(request, "time_zone_is_default", False),
        "language_choices": SimpleLazyObject(language_choices),
    }
