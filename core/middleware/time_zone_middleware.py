from __future__ import annotations

import zoneinfo
from urllib.parse import unquote

from django.http import HttpRequest, HttpResponse
from django.utils import timezone

from core.i18n import parse_time_zone

# Set by static/js/locale.js to the browser's IANA time zone (e.g. "Europe/Berlin"), only with the visitor's consent
# (cookie banner category "timezone"); described in the privacy policy (home/templates/datenschutz.html).
TIME_ZONE_COOKIE = "cq_time_zone"
SESSION_KEY = "time_zone"


class UserTimeZoneMiddleware:
    """Shows all times in the user's time zone; everything is still stored in UTC.

    Order of preference: the time zone saved in the profile, the browser's time zone (cookie), ``TIME_ZONE``.
    A profile without a time zone adopts the browser's one, so users who consented never have to set it by hand.
    ``request.time_zone_is_default`` tells templates whether the site's default is shown.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        time_zone = resolve_time_zone(request)
        request.time_zone_is_default = time_zone is None
        if time_zone is None:
            timezone.deactivate()
        else:
            timezone.activate(time_zone)
        try:
            return self.get_response(request)
        finally:
            timezone.deactivate()


def resolve_time_zone(request: HttpRequest) -> zoneinfo.ZoneInfo | None:
    browser_time_zone_name = unquote(request.COOKIES.get(TIME_ZONE_COOKIE, ""))  # locale.js URL-encodes the "/"
    browser_time_zone = parse_time_zone(browser_time_zone_name)
    if not request.user.is_authenticated:
        return browser_time_zone
    if session_time_zone := parse_time_zone(request.session.get(SESSION_KEY)):
        return session_time_zone  # saves loading the profile on every page
    profile = getattr(request.user, "usererweitert", None)
    if profile is None:
        return browser_time_zone
    if not parse_time_zone(profile.time_zone) and browser_time_zone is not None:
        type(profile).objects.filter(pk=profile.pk).update(time_zone=browser_time_zone_name)
        profile.time_zone = browser_time_zone_name
    remember_time_zone(request, profile.time_zone)
    return parse_time_zone(profile.time_zone)


def remember_time_zone(request: HttpRequest, name: str) -> None:
    """Store the user's time zone for the following requests of this session (empty: none known yet)."""
    if parse_time_zone(name):
        request.session[SESSION_KEY] = name
    else:
        request.session.pop(SESSION_KEY, None)
