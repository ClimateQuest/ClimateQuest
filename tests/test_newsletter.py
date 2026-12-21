"""Newsletter: public overview and detail pages, staff-only creation, delivery and the subscription setting."""

from unittest import mock

import pytest
from django.core import mail

from core.all_messages import all_messages
from home.models import Benachrichtigung
from newsletter.models import Newsletter
from newsletter.views import get_newsletter_recipients
from tests.conftest import flash
from utils import functions as fn

VALID_POST = {"title_de": "Titel", "title_en": "Title", "content_de": "<p>Inhalt</p>", "content_en": "<p>Content</p>"}


def make_newsletter(**fields) -> Newsletter:
    values = {"title_de": "Titel", "title_en": "Title", "content_de": "<p>Inhalt</p>", "content_en": "<p>Content</p>"}
    return Newsletter.objects.create(**{**values, **fields})


def test_overview_lists_newest_first(client, db):
    old, new = make_newsletter(title_de="Alt"), make_newsletter(title_de="Neu")
    response = client.get("/newsletter/newsletter_overview/")
    assert response.status_code == 200
    assert list(response.context["newsletters"]) == [new, old]


def test_overview_without_newsletters(client, db):
    assert "Es gibt derzeit keine Newsletter." in client.get("/newsletter/newsletter_overview/").content.decode()


def test_detail_in_both_languages(client, en_client, db):
    newsletter = make_newsletter()
    german = client.get(f"/newsletter/newsletter_detail/{newsletter.id}").content.decode()
    assert "<title>Newsletter: Titel - ClimateQuest</title>" in german
    assert "<i>Titel</i>" in german and "<p>Inhalt</p>" in german
    english = en_client.get(f"/newsletter/newsletter_detail/{newsletter.id}").content.decode()
    assert "<i>Title</i>" in english and "<p>Content</p>" in english


def test_missing_newsletter_redirects_to_overview(client, db):
    response = client.get("/newsletter/newsletter_detail/999")
    assert response.url == "/newsletter/newsletter_overview/"
    assert flash(response) == [str(all_messages["newsletter_not_existing"])]


def test_add_requires_login(client, db):
    response = client.post("/newsletter/add_newsletter/", VALID_POST)
    assert "/personals/login/" in response.url
    assert not Newsletter.objects.exists()


def test_add_is_staff_only(logged_in):
    response = logged_in.post("/newsletter/add_newsletter/", VALID_POST)
    assert response.url == "/dashboard/"
    assert flash(response) == [str(all_messages["not_authorized_to_visit"])]
    assert not Newsletter.objects.exists()


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


def test_add_form_page(staff_client):
    assert staff_client.get("/newsletter/add_newsletter/").status_code == 200


@pytest.mark.parametrize("missing", ["title_de", "title_en", "content_de", "content_en"])
def test_add_with_missing_field(staff_client, missing):
    response = staff_client.post("/newsletter/add_newsletter/", {**VALID_POST, missing: "  "})
    assert response.status_code == 200
    assert flash(response) == [str(all_messages["missing_required_inputs"])]
    assert not Newsletter.objects.exists()


def test_add_creates_and_sends_newsletter(staff_client):
    with mock.patch("newsletter.views.send_newsletter") as send:
        response = staff_client.post(
            "/newsletter/add_newsletter/", {**VALID_POST, "content_de": "<p>Inhalt</p><script>x</script>"}
        )
    newsletter = Newsletter.objects.get()
    assert response.url == f"/newsletter/newsletter_detail/{newsletter.id}"
    assert "<script>" not in newsletter.content_de
    assert send.call_args.args[1] == newsletter


def test_send_newsletter_notifies_recipients_with_the_title(staff_client, make_user):
    make_user("Paul", email="paul@x.de", mail_verified=True)
    staff_client.post("/newsletter/add_newsletter/", VALID_POST)
    note = Benachrichtigung.objects.get()
    assert (note.user.username, note.benachrichtigung_de, note.benachrichtigung_en) == ("Paul", "Titel", "Title")
    assert note.url == f"/newsletter/newsletter_detail/{Newsletter.objects.get().id}"
    assert [m.subject for m in mail.outbox] == ["ClimateQuest - Neuer Newsletter"]
    assert "#newsletter_checkbox" in mail.outbox[0].alternatives[0][0]


def test_recipients_are_limited_while_testing(make_user):
    paul = make_user("Paul")
    make_user("someone")
    assert list(get_newsletter_recipients()) == [paul]


def test_newsletter_notification_head_in_english(make_user, rf):
    en_user = make_user("en_user", lang="en")
    request = rf.get("/")
    request.user = en_user
    with mock.patch("utils.functions.send_push", return_value=200) as push:
        fn.create_notification(request, "de", "en", user=en_user, newsletter=True)
    assert push.call_args.kwargs["head"] == "New newsletter"


def test_newsletter_setting(logged_in, user):
    assert logged_in.get("/personals/get_newsletter_settings/").json() == {"newsletter": True}
    logged_in.post("/personals/settings/", {"change_newsletter_settings": "1"})
    user.usererweitert.refresh_from_db()
    assert user.usererweitert.newsletter is False
    assert logged_in.get("/personals/get_newsletter_settings/").json() == {"newsletter": False}
