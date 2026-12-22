"""Newsletter: public overview and detail pages, staff-only creation, delivery and the subscription setting."""

import pytest

from core.all_messages import all_messages
from newsletter.models import Newsletter
from tests.conftest import flash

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


def test_missing_newsletter_is_not_found(client, db):
    assert client.get("/newsletter/newsletter_detail/999").status_code == 404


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


def test_newsletter_setting(logged_in, user):
    assert logged_in.get("/personals/get_newsletter_settings/").json() == {"newsletter": True}
    logged_in.post("/personals/settings/", {"change_newsletter_settings": "1"})
    user.usererweitert.refresh_from_db()
    assert user.usererweitert.newsletter is False
    assert logged_in.get("/personals/get_newsletter_settings/").json() == {"newsletter": False}
