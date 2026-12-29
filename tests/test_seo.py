"""Search engine, AI and app-store signals: head tags, structured data, crawler files and the web manifest."""

import json
import re
from datetime import datetime
from pathlib import Path
from unittest import mock

import pytest
from allauth.socialaccount.models import SocialApp
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sites.models import Site
from django.test import Client
from django.utils import timezone

from artikel.models import Artikel
from artikel.models import Category as ArtikelCategory
from events.models import Event
from forum.models import Category as ForumCategory
from forum.models import ForumPost
from newsletter.models import Newsletter
from petitions.models import Category as PetitionCategory
from petitions.models import Petition

APP_STORE = "https://apps.apple.com/de/app/climatequest/id6759392266"
PLAY_STORE = "https://play.google.com/store/apps/details?id=de.climate_quest.climatequest"


def head_of(response) -> str:
    html = response.content.decode()
    return html[: html.index("</head>")]


def structured_data(response) -> list[dict]:
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', response.content.decode(), re.S)
    return [json.loads(block) for block in blocks]


# ---- head tags ------------------------------------------------------------------------------------------


def test_home_head_has_one_description_canonical_and_hreflang(client, db):
    head = head_of(client.get("/"))
    assert head.count('name="description"') == 1
    assert '<link rel="canonical" href="https://climate-quest.de/de/">' in head
    assert '<link rel="alternate" hreflang="de" href="https://climate-quest.de/de/">' in head
    assert '<link rel="alternate" hreflang="en" href="https://climate-quest.de/en/">' in head
    assert '<link rel="alternate" hreflang="x-default" href="https://climate-quest.de/de/">' in head
    assert '<meta property="og:url" content="https://climate-quest.de/de/">' in head
    assert '<meta name="robots" content="index, follow">' in head
    assert "user-scalable=no" not in head


def test_canonical_drops_query_strings_and_follows_the_language(en_client, db):
    head = head_of(en_client.get("/artikel/artikel_overview/?sort=new"))
    assert '<link rel="canonical" href="https://climate-quest.de/en/artikel/artikel_overview/">' in head
    assert '<meta property="og:locale" content="en_GB">' in head


def test_home_title_and_single_h1(client, db):
    html = client.get("/").content.decode()
    assert "<title>Klimapunkte sammeln und CO₂ sparen - ClimateQuest</title>" in html
    assert html.count("<h1") == 1


def test_brand_is_not_repeated_in_titles(client, db):
    assert "<title>Hall of Fame - ClimateQuest</title>" in client.get("/hall_of_fame/hall_of_fame/").content.decode()


@pytest.fixture
def google_app(db) -> None:
    app = SocialApp.objects.create(provider="google", name="google", client_id="id", secret="s")
    app.sites.add(Site.objects.get_current())


@pytest.mark.parametrize("url", ["/personals/login/", "/personals/reset_password/"])
def test_login_pages_are_not_indexed(client, google_app, url):
    assert '<meta name="robots" content="noindex, follow">' in head_of(client.get(url))


def test_personal_pages_are_not_indexed(logged_in, other):
    head = head_of(logged_in.get(f"/users/level/{other.id}/"))
    assert '<meta name="robots" content="noindex, follow">' in head
    assert head.count('name="robots"') == 1


def test_private_pages_keep_their_noindex_nofollow(logged_in):
    head = head_of(logged_in.get("/personals/settings/"))
    assert '<meta name="robots" content="noindex, nofollow">' in head
    assert head.count('name="robots"') == 1


@pytest.mark.parametrize(("month", "loaded"), [(12, True), (6, False)])
def test_christmas_theme_only_in_december(client, db, month, loaded):
    with mock.patch("django.template.defaulttags.datetime") as fake:
        fake.now.return_value = datetime(2026, month, 10, tzinfo=timezone.get_current_timezone())
        html = client.get("/support/").content.decode()
    assert ("js/christmas" in html) is loaded


# ---- app store links -------------------------------------------------------------------------------------


def test_store_badges_on_home_and_in_footer(client, db):
    html = client.get("/").content.decode()
    assert html.count('class="store-badges" hidden') == 2
    assert f'href="{APP_STORE}"' in html and f'href="{PLAY_STORE}"' in html


def test_home_hides_the_download_section_for_logged_in_users(logged_in):
    # Footer only: the call to action is for visitors.
    assert logged_in.get("/").content.decode().count('class="store-badges"') == 1


# ---- structured data -------------------------------------------------------------------------------------


def test_app_structured_data_lists_both_stores_and_no_invented_rating(client, db):
    (data,) = structured_data(client.get("/"))
    app = next(node for node in data["@graph"] if node["@type"] == "SoftwareApplication")
    assert app["operatingSystem"] == "Android, iOS, Web"
    assert set(app["installUrl"]) == {APP_STORE, PLAY_STORE}
    assert "aggregateRating" not in app
    assert {node["@type"] for node in data["@graph"]} == {"Organization", "WebSite", "SoftwareApplication"}


def test_app_structured_data_on_the_mobile_apps_page_only_where_it_belongs(client, db):
    assert len(structured_data(client.get("/pages/mobile-apps/"))) == 1
    assert structured_data(client.get("/support/")) == []


@pytest.fixture
def artikel(user: User) -> Artikel:
    return Artikel.objects.create(
        name_de='Tipps "CO2"',
        name_en="Tips",
        content_de="<p>Spare CO2 im Alltag.</p>",
        content_en="<p>Save CO2 every day.</p>",
        creator=user,
        category=ArtikelCategory.objects.create(title="c"),
    )


def test_article_page_describes_itself(client, en_client, artikel):
    response = client.get(f"/artikel/artikel_detail/{artikel.id}-tipps-co2")
    head = head_of(response)
    assert head.count('content="Spare CO2 im Alltag."') == 2  # description and og:description
    assert "<title>Tipps &quot;CO2&quot; - ClimateQuest</title>" in head
    assert '<meta property="og:type" content="article">' in head
    german = f"https://climate-quest.de/de/artikel/artikel_detail/{artikel.id}-tipps-co2"
    assert f'<link rel="canonical" href="{german}">' in head
    assert (
        f'<link rel="alternate" hreflang="en" href="https://climate-quest.de/en/artikel/artikel_detail/{artikel.id}-tips">'
        in head
    )
    (data,) = structured_data(response)
    assert (data["@type"], data["headline"], data["author"]["name"]) == ("Article", 'Tipps "CO2"', "alice")
    assert data["mainEntityOfPage"] == german
    english = head_of(en_client.get(f"/artikel/artikel_detail/{artikel.id}-tips"))
    assert "<title>Tips - ClimateQuest</title>" in english
    assert "Save CO2 every day." in english


@pytest.mark.parametrize("suffix", ["", "-old-title"])
def test_old_article_addresses_move_permanently(client, artikel, suffix):
    response = client.get(f"/artikel/artikel_detail/{artikel.id}{suffix}?a=1")
    assert response.status_code == 301
    assert response.url == f"/de/artikel/artikel_detail/{artikel.id}-tipps-co2?a=1"


def test_article_slug_and_excerpt(artikel):
    artikel.name_de = "Über Straßen: CO₂ sparen"
    assert artikel.slug == "ueber-strassen-co2-sparen"
    artikel.content_de = "<h2>Titel</h2><p>A&nbsp;&amp;<br>B</p>"
    assert artikel.excerpt() == "Titel A & B"
    artikel.content_de = f"<p>{'wort ' * 100}</p>"
    assert len(artikel.excerpt()) <= 155
    artikel.name_de = "气候"
    assert artikel.get_absolute_url() == f"/artikel/artikel_detail/{artikel.id}"


def test_event_page_has_event_structured_data(client, user):
    event = Event.objects.create(
        name="Clean-up",
        description="<b>Müll</b> sammeln",
        adress="Berlin",
        date_time=timezone.now(),
        duration=1,
        creator=user,
    )
    response = client.get(event.get_absolute_url())
    assert '<meta name="description" content="Müll sammeln">' in head_of(response)
    (data,) = structured_data(response)
    assert (data["@type"], data["name"], data["location"]["name"]) == ("Event", "Clean-up", "Berlin")


def test_petition_description_contains_the_petition(client, user):
    petition = Petition.objects.create(
        title_de="Rettet den Wald",
        title_en="Save the forest",
        content_de="Bitte unterschreiben.",
        content_en="Please sign.",
        goal=10,
        creator=user,
        category=PetitionCategory.objects.create(title="Umwelt"),
    )
    head = head_of(client.get(petition.get_absolute_url()))
    assert '<meta name="description" content="Bitte unterschreiben.">' in head
    assert '<meta property="og:title" content="Rettet den Wald">' in head


# ---- crawler files ---------------------------------------------------------------------------------------


def test_llms_txt_answers_without_redirect(db):
    response = Client().get("/llms.txt")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")
    text = response.content.decode()
    assert text.startswith("# ClimateQuest") and APP_STORE in text and PLAY_STORE in text


def test_language_redirect_varies_on_language_and_cookie(db):
    response = Client().get("/support/", HTTP_ACCEPT_LANGUAGE="de")
    assert response.url == "/de/support/"
    assert "Accept-Language" in response["Vary"] and "Cookie" in response["Vary"]


# ---- web manifest ----------------------------------------------------------------------------------------


def test_manifest_points_to_the_store_apps():
    manifest = json.loads((Path(settings.BASE_DIR) / "static/pwa/manifest.json").read_text())
    assert manifest["prefer_related_applications"] is True
    assert {app["platform"] for app in manifest["related_applications"]} == {"play", "itunes"}
    assert all(icon["type"] == "image/png" for icon in manifest["icons"])


def _newsletter(user: User) -> Newsletter:
    return Newsletter.objects.create(title_de="Grüße", title_en="Greetings", content_de="<p>Hallo</p><p>Welt</p>")


def _petition(user: User) -> Petition:
    category = PetitionCategory.objects.create(title="c")
    return Petition.objects.create(
        title_de="Grüße",
        title_en="Greetings",
        content_de="<p>Hallo</p><p>Welt</p>",
        goal=1,
        creator=user,
        category=category,
    )


def _post(user: User) -> ForumPost:
    category = ForumCategory.objects.create(title="c")
    return ForumPost.objects.create(
        title_de="Grüße", title_en="Greetings", content_de="<p>Hallo</p><p>Welt</p>", creator=user, category=category
    )


def _event(user: User) -> Event:
    return Event.objects.create(
        name_de="Grüße",
        name_en="Greetings",
        description_de="<p>Hallo</p><p>Welt</p>",
        adress="Berlin",
        date_time=timezone.now(),
        duration=1,
        creator=user,
    )


@pytest.mark.parametrize(
    "factory, path, end",
    [
        (_newsletter, "/newsletter/newsletter_detail/", ""),
        (_petition, "/petitions/petition_detail/", "/"),
        (_post, "/forum/post_detail/", "/"),
        (_event, "/events/detail/", "/"),
    ],
)
def test_content_pages_have_readable_addresses_and_descriptions(client, user, factory, path, end):
    page = factory(user)
    german = f"{path}{page.pk}-gruesse{end}"
    for old in (f"{path}{page.pk}{end}", f"{path}{page.pk}-old{end}"):
        response = client.get(old)
        assert (response.status_code, response.url) == (301, f"/de{german}")
    head = head_of(client.get(german))
    assert "<title>Grüße - ClimateQuest</title>" in head
    assert '<meta property="og:title" content="Grüße">' in head
    assert head.count('content="Hallo Welt"') == 2  # description and og:description
    assert f'<link rel="canonical" href="https://climate-quest.de/de{german}">' in head
    english = f"https://climate-quest.de/en{path}{page.pk}-greetings{end}"
    assert f'<link rel="alternate" hreflang="en" href="{english}">' in head
