"""Storage on the visitor's device (§ 25 TDDDG) and its documentation in the privacy policy."""

import re
from pathlib import Path

import pytest
from django.contrib.messages import get_messages

from core.middleware.time_zone_middleware import TIME_ZONE_COOKIE
from personals.models import UserErweitert
from tests.test_shared_helpers import make_request
from utils.action_feedback import REVIEW_PROMPT_LEVEL, request_review

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_FILES = [
    *ROOT.glob("static/**/*.js"),
    *ROOT.glob("templates/**/*.html"),
    *ROOT.glob("*/templates/**/*.html"),
]
LOCAL_STORAGE_KEY = re.compile(r"localStorage\.setItem\(\s*['\"]([^'\"]+)['\"]")
DOCUMENTED_STORAGE = [
    "sessionid",
    "csrftoken",
    "messages",
    TIME_ZONE_COOKIE,
    "cookieConsent",
    "cookieConsentSavedAt",
    "cq-christmas",
    "push-subscription-synced",
]
TIME_ZONE_NOTE = 'class="time-zone-note"'


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


@pytest.fixture
def privacy_policy(client, db) -> str:
    return client.get("/datenschutz/").content.decode()


def test_every_storage_entry_is_documented(privacy_policy):
    for name in DOCUMENTED_STORAGE:
        assert f"<code>{name}</code>" in privacy_policy, name


def test_no_undocumented_local_storage_keys_are_written():
    written = {key for path in SCRIPT_FILES for key in LOCAL_STORAGE_KEY.findall(path.read_text(encoding="utf-8"))}
    assert written <= set(DOCUMENTED_STORAGE), written - set(DOCUMENTED_STORAGE)
    assert "var STORAGE_KEY = 'cq-christmas';" in read("static/js/christmas.js")


def test_rating_prompt_stores_nothing_in_the_browser():
    assert "rating-count" not in read("templates/base.html")


def test_time_zone_cookie_lifetime_and_consent_match_the_policy(privacy_policy):
    locale_js = read("static/js/locale.js")
    assert "TIME_ZONE_COOKIE_MAX_AGE = 180 * 24 * 60 * 60" in locale_js
    assert "consent.timezone === true" in locale_js
    assert "180 Tage" in privacy_policy
    assert "timezone: {" in read("static/js/cookie-consent.js")


def test_privacy_policy_covers_time_zone_login_and_push(privacy_policy):
    for anchor in ('id="cookies"', 'id="zeitzone"', 'id="social-login"', 'id="push"'):
        assert anchor in privacy_policy
    assert "data-open-cookie-settings" in privacy_policy  # consent can be withdrawn from the policy itself


def test_visitors_without_time_zone_consent_see_the_default_zone_note(client, db):
    page = client.get("/support/").content.decode()
    assert TIME_ZONE_NOTE in page and "Europe/Berlin" in page
    assert "data-open-cookie-settings" in page
    assert "#change_time_zone_h3" not in page  # no settings without an account


def test_no_note_when_the_browsers_time_zone_is_known(client, db):
    client.cookies[TIME_ZONE_COOKIE] = "Asia/Tokyo"
    assert TIME_ZONE_NOTE not in client.get("/support/").content.decode()


def test_logged_in_users_can_choose_their_time_zone_instead(logged_in, user):
    page = logged_in.get("/support/").content.decode()
    assert TIME_ZONE_NOTE in page and "/personals/settings/#change_time_zone_h3" in page
    UserErweitert.objects.filter(user=user).update(time_zone="Europe/Vienna")
    assert TIME_ZONE_NOTE not in logged_in.get("/support/").content.decode()


def test_settings_offer_the_browsers_time_zone_on_click(logged_in):
    assert "data-use-browser-time-zone" in logged_in.get("/personals/settings/").content.decode()


@pytest.mark.parametrize(
    ("level_number", "tags"),
    [(REVIEW_PROMPT_LEVEL, "rating-prompt info"), (REVIEW_PROMPT_LEVEL + 1, "info"), (1, "info")],
)
def test_the_website_asks_for_a_review_only_at_one_level(level_number, tags):
    request = make_request()
    request_review(request, level_number)
    [message] = get_messages(request)
    assert (message.message, message.tags) == ("request-review", tags)


def test_rating_prompt_is_rendered_only_when_the_server_asks(logged_in, user, action_type, levels):
    from tests.test_aktionen import form

    page = logged_in.post("/aktionen/add/", form(action_type, action_quantity="50"), follow=True).content.decode()
    assert "rating-modal" in page and "modal.classList.add('visible')" in page
    assert "intent://review#Intent;scheme=climatequest;" in page  # asks the Android app
    page = logged_in.post("/aktionen/add/", form(action_type, action_quantity="1"), follow=True).content.decode()
    assert "modal.classList.add('visible')" not in page
