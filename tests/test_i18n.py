"""Language-independent infrastructure: languages from settings, fallbacks, right-to-left, time zones, newsletter."""

import datetime
from pathlib import Path
from unittest import mock

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import Client
from django.utils import timezone, translation

from artikel.models import Artikel
from artikel.models import Category as ArtikelCategory
from core import i18n, translated_queries
from core.all_messages import all_messages
from core.management.commands import makemessages
from core.middleware.time_zone_middleware import TIME_ZONE_COOKIE
from home.models import Benachrichtigung
from newsletter.models import Newsletter
from personals.models import UserErweitert
from tests.conftest import flash
from tests.wizard_helpers import wizard_data, wizard_messages

pytestmark = pytest.mark.usefixtures("no_push")


@pytest.fixture
def german_only(user):
    category = ArtikelCategory.objects.create(title_de="Klima", title_en="Climate")
    return Artikel.objects.create(name_de="Nur Deutsch", content_de="<p>Inhalt</p>", creator=user, category=category)


# ---- fallback ---------------------------------------------------------------------------------------------------


def test_missing_language_falls_back_and_says_so(en_client, german_only):
    html = en_client.get(f"/artikel/artikel_detail/{german_only.id}").content.decode()
    assert "Nur Deutsch" in html and 'class="fallback-notice"' in html
    assert 'lang="de"' in html  # the German text is marked as German for screen readers


def test_no_notice_when_the_language_exists(client, german_only):
    html = client.get(f"/artikel/artikel_detail/{german_only.id}").content.decode()
    assert 'class="fallback-notice"' not in html


def test_fallback_prefers_english_over_other_languages(user):
    category = ArtikelCategory.objects.create(title_en="Climate")
    artikel = Artikel.objects.create(
        name_en="English", name_de="Deutsch", content_en="c", creator=user, category=category
    )
    with translation.override("de"):
        assert (artikel.name, i18n.displayed_language(artikel, "content")) == ("Deutsch", "en")
    assert i18n.displayed_language(Artikel(), "name") is None


def test_lazy_translated_values_follow_the_active_language(user, german_only):
    german_only.name_en = "English"
    value = i18n.translated_value(german_only, "name")
    with translation.override("en"):
        assert str(value) == "English"
    with translation.override("de"):
        assert str(value) == "Nur Deutsch"


def test_text_of_the_active_language_with_fallback():
    with translation.override("de"):
        assert i18n.in_active_language({"en": "en", "de": ""}) == "en"
        assert i18n.in_active_language({}) == ""


# ---- searching and sorting translated content --------------------------------------------------------------------


def test_search_finds_content_in_any_language_and_sorts_by_the_shown_text(user, german_only):
    english = Artikel.objects.create(name_en="Apple", content_en="c", creator=user, category=german_only.category)
    articles = Artikel.objects.all()
    assert list(translated_queries.contains(articles, "name", "deutsch")) == [german_only]
    with translation.override("en"):
        assert list(translated_queries.order_by(articles, "name")) == [english, german_only]
        assert list(translated_queries.order_by(articles, "-name")) == [german_only, english]
    assert list(translated_queries.contains(articles, "creator__username", user.username)) == [german_only, english]
    assert list(translated_queries.order_by(articles, "-pk")) == [english, german_only]


# ---- languages come from settings -------------------------------------------------------------------------------


def test_language_choices_follow_settings(settings):
    settings.LANGUAGES = [("en", "English"), ("de", "Deutsch"), ("ar", "Arabic")]
    codes = [choice["code"] for choice in i18n.language_choices()]
    assert codes == ["en", "de", "ar"]
    assert next(choice for choice in i18n.language_choices() if choice["code"] == "ar")["bidi"] is True
    assert i18n.is_supported_language("ar") and not i18n.is_supported_language("fr")


def test_a_right_to_left_language_gets_a_mirrored_page(settings, db):
    settings.LANGUAGES = [*settings.LANGUAGES, ("ar", "Arabic")]
    response = Client().get("/ar/support/")
    html = response.content.decode()
    assert response.status_code == 200 and response["Content-Language"] == "ar"
    assert '<html lang="ar" dir="rtl">' in html


def test_new_language_gets_its_url_prefix_and_its_catalog(settings, tmp_path):
    settings.LANGUAGES = [*settings.LANGUAGES, ("pt-br", "Português")]
    assert Client().get("/pt-br/support/").status_code == 200
    assert makemessages.target_locales() == ["en", "pt_BR"]


def test_makemessages_adds_new_languages_and_skips_third_party_code(settings, tmp_path):
    (tmp_path / "fr").mkdir()
    settings.LOCALE_PATHS = [tmp_path]
    with mock.patch("django.core.management.commands.makemessages.Command.handle", return_value="") as handle:
        call_command("makemessages", all=True)
        call_command("makemessages", locale=["en"])
    first, second = (call.kwargs for call in handle.call_args_list)
    assert first["locale"] == ["en", "fr"] and first["all"] is False
    assert "venv/*" in first["ignore_patterns"]
    assert second["locale"] == ["en"]


def test_every_configured_language_has_a_catalog(settings):
    root = Path(settings.BASE_DIR)
    for locale in makemessages.target_locales():
        assert (root / "locale" / locale / "LC_MESSAGES" / "django.po").exists(), locale


def test_language_neutral_files_are_not_redirected(db):
    assert Client().get("/sw.js").status_code == 200
    assert Client().get("/.well-known/assetlinks.json").status_code == 200


def test_the_offline_page_is_localised(client, en_client):
    assert '<html lang="en" dir="ltr">' in en_client.get("/offline/").content.decode()


# ---- time zones -------------------------------------------------------------------------------------------------


def current_zone(client, path="/support/"):
    return client.get(path).context["CURRENT_TIME_ZONE"]


def test_anonymous_visitors_use_their_browsers_time_zone(client, db):
    assert current_zone(client) == "Europe/Berlin"
    client.cookies[TIME_ZONE_COOKIE] = "Asia/Tokyo"
    assert current_zone(client) == "Asia/Tokyo"
    client.cookies[TIME_ZONE_COOKIE] = "America%2FArgentina%2FBuenos_Aires"  # as written by static/js/locale.js
    assert current_zone(client) == "America/Argentina/Buenos_Aires"
    client.cookies[TIME_ZONE_COOKIE] = "Mars/Olympus"
    assert current_zone(client) == "Europe/Berlin"


def test_a_profile_adopts_the_browsers_time_zone_once(logged_in, user):
    logged_in.cookies[TIME_ZONE_COOKIE] = "Asia/Tokyo"
    assert current_zone(logged_in) == "Asia/Tokyo"
    assert UserErweitert.objects.get(user=user).time_zone == "Asia/Tokyo"
    logged_in.cookies[TIME_ZONE_COOKIE] = "America/Lima"
    assert current_zone(logged_in) == "Asia/Tokyo"  # an explicit setting wins over the browser


def test_without_any_time_zone_the_site_default_is_used(logged_in, user):
    assert current_zone(logged_in) == "Europe/Berlin"
    assert UserErweitert.objects.get(user=user).time_zone == ""
    assert timezone.get_current_timezone_name() == "Europe/Berlin"  # deactivated after the request


def test_users_without_profile_use_the_cookie(client, db):
    from django.contrib.auth.models import User

    client.force_login(User.objects.create_user("bare"))
    client.cookies[TIME_ZONE_COOKIE] = "Asia/Tokyo"
    assert current_zone(client, "/support/") == "Asia/Tokyo"


def test_time_zone_can_be_changed_in_the_settings(logged_in, user):
    response = logged_in.post("/personals/settings/", {"change_time_zone": "1", "time_zone": "America/New_York"})
    assert flash(response)[-1] == str(all_messages["time_zone_changed"])
    assert UserErweitert.objects.get(user=user).time_zone == "America/New_York"
    for invalid in ("Mars/Olympus", "", "../etc/passwd"):
        response = logged_in.post("/personals/settings/", {"change_time_zone": "1", "time_zone": invalid})
        assert flash(response)[-1] == str(all_messages["invalid_time_zone"])
    assert "America/New_York" in logged_in.get("/personals/settings/").context["time_zones"]


def test_time_zone_names_are_parsed_safely():
    assert i18n.parse_time_zone("Europe/Berlin").key == "Europe/Berlin"
    assert i18n.parse_time_zone("/absolute") is None
    assert i18n.parse_time_zone(None) is None


def test_mails_use_the_recipients_language_and_time_zone(make_user):
    recipient = make_user("tokyo", lang="en")
    recipient.usererweitert.time_zone = "Asia/Tokyo"
    with i18n.recipient_locale(recipient):
        assert (translation.get_language(), timezone.get_current_timezone_name()) == ("en", "Asia/Tokyo")
    assert i18n.user_language(None) == "de" and i18n.user_time_zone(None).key == "Europe/Berlin"


# ---- newsletter ---------------------------------------------------------------------------------------------------


def newsletter_form(**texts):
    return wizard_data(texts or {"de": {"title": "Titel", "content": "<p>Inhalt</p>"}}, confirm_sending="on")


def test_only_staff_can_write_newsletters(logged_in):
    response = logged_in.get("/newsletter/add_newsletter/")
    assert flash(response)[-1] == str(all_messages["not_authorized_to_visit"])


def test_newsletter_goes_to_every_subscriber_in_their_language(client, staff, make_user):
    english = make_user("english", lang="en", email="en@x.de", mail_verified=True)
    german = make_user("german", lang="de", email="de@x.de", mail_verified=True)
    unsubscribed = make_user("quiet")
    UserErweitert.objects.filter(user=unsubscribed).update(newsletter=False)
    client.force_login(staff)
    assert client.get("/newsletter/add_newsletter/").status_code == 200
    response = client.post(
        "/newsletter/add_newsletter/",
        newsletter_form(
            de={"title": "Titel", "content": "<p>Inhalt</p>"}, en={"title": "Title", "content": "<p>Text</p>"}
        ),
    )
    newsletter = Newsletter.objects.get()
    assert response.url == f"/newsletter/newsletter_detail/{newsletter.id}"
    assert not Benachrichtigung.objects.filter(user=unsubscribed).exists()
    assert Benachrichtigung.objects.get(user=german).benachrichtigung_de == "Titel"
    bodies = {message.to[0]: message.body for message in mail.outbox}
    assert "Text" in bodies["en@x.de"] and "Inhalt" in bodies["de@x.de"]
    assert {english, german} <= {n.user for n in Benachrichtigung.objects.all()}


def test_newsletter_needs_confirmation_and_texts(client, staff):
    client.force_login(staff)
    response = client.post("/newsletter/add_newsletter/", wizard_data({"de": {"title": "", "content": ""}}))
    assert len(wizard_messages(response)) == 3
    assert not Newsletter.objects.exists()


def test_newsletter_pages(client, db):
    newsletter = Newsletter.objects.create(title_de="Alt", content_de="<p>a</p>")
    assert list(client.get("/newsletter/newsletter_overview/").context["newsletters"]) == [newsletter]
    assert client.get(f"/newsletter/newsletter_detail/{newsletter.id}").status_code == 200
    assert client.get("/newsletter/newsletter_detail/999").status_code == 404


def test_event_dates_are_shown_in_the_users_time_zone(logged_in, user):
    from events.models import Event

    start = datetime.datetime(2030, 1, 1, 12, 0, tzinfo=datetime.UTC)
    event = Event.objects.create(name_de="E", description_de="d", adress="a", date_time=start, duration=1, creator=user)
    UserErweitert.objects.filter(user=user).update(time_zone="Asia/Tokyo")
    html = logged_in.get(f"/events/edit/{event.id}/").content.decode()
    assert 'value="2030-01-01T21:00"' in html  # 12:00 UTC is 21:00 in Tokyo


def test_newsletter_setting_endpoint(logged_in):
    assert logged_in.get("/personals/get_newsletter_settings/").json() == {"newsletter": True}


def test_absolute_links_in_mails_stay_untouched(make_user):
    from django.test import RequestFactory

    from utils.functions import send_mail_function

    recipient = make_user("linked", email="l@x.de", mail_verified=True)
    request = RequestFactory().get("/")
    request.user = recipient
    assert send_mail_function(request=request, subject="s", message="m", user=recipient, url="https://example.org/x")
    assert "https://example.org/x" in mail.outbox[0].alternatives[0][0]


def test_newsletter_mails_follow_the_newsletter_setting_only(client, staff, make_user):
    reader = make_user("reader", email="r@x.de", mail_verified=True, mailinglist=False)
    client.force_login(staff)
    client.post("/newsletter/add_newsletter/", newsletter_form())
    assert [message.to for message in mail.outbox] == [[reader.email]]


def test_weekly_tracking_uses_the_users_day(make_user, action_type):
    from aktionen.models import Aktion, TrackedActions
    from aktionen.views import add_weekly_tracking_action

    action_type.track_weekly = True
    action_type.save()
    tokyo = make_user("tokyo")
    UserErweitert.objects.filter(user=tokyo).update(time_zone="Asia/Tokyo")
    late_evening_in_berlin = datetime.datetime(2026, 3, 18, 22, 30, tzinfo=datetime.UTC)  # already the 19th in Tokyo
    TrackedActions.objects.create(action=action_type, user=tokyo, since=datetime.date(2026, 3, 1))
    with mock.patch("django.utils.timezone.now", return_value=late_evening_in_berlin):
        add_weekly_tracking_action()
    assert Aktion.objects.get(user=tokyo).date == datetime.date(2026, 3, 19)


def test_the_time_zone_is_remembered_for_the_session(logged_in, user):
    UserErweitert.objects.filter(user=user).update(time_zone="Asia/Tokyo")
    assert current_zone(logged_in) == "Asia/Tokyo"
    UserErweitert.objects.filter(user=user).update(time_zone="America/Lima")  # e.g. changed on another device
    assert current_zone(logged_in) == "Asia/Tokyo"
    logged_in.post("/personals/settings/", {"change_time_zone": "1", "time_zone": "Europe/Paris"})
    assert current_zone(logged_in) == "Europe/Paris"
