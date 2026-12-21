from __future__ import annotations

import zoneinfo

from django.http import HttpRequest, HttpResponse
from django.utils import timezone

from core.i18n import parse_time_zone

# Set by static/js/locale.js to the browser's IANA time zone (e.g. "Europe/Berlin").
TIME_ZONE_COOKIE = "cq_time_zone"


class UserTimeZoneMiddleware:
    """Shows all times in the user's time zone; everything is still stored in UTC.

    Order of preference: the time zone saved in the profile, the browser's time zone (cookie), ``TIME_ZONE``.
    A profile without a time zone adopts the browser's one, so users never have to set it by hand.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        time_zone = resolve_time_zone(request)
        if time_zone is None:
            timezone.deactivate()
        else:
            timezone.activate(time_zone)
        try:
            return self.get_response(request)
        finally:
            timezone.deactivate()


def resolve_time_zone(request: HttpRequest) -> zoneinfo.ZoneInfo | None:
    browser_time_zone_name = request.COOKIES.get(TIME_ZONE_COOKIE, "")
    browser_time_zone = parse_time_zone(browser_time_zone_name)
    profile = getattr(request.user, "usererweitert", None) if request.user.is_authenticated else None
    if profile is None:
        return browser_time_zone
    if profile_time_zone := parse_time_zone(profile.time_zone):
        return profile_time_zone
    if browser_time_zone is not None:
        type(profile).objects.filter(pk=profile.pk).update(time_zone=browser_time_zone_name)
        profile.time_zone = browser_time_zone_name
    return browser_time_zone
