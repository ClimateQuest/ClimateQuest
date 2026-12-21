"""The data migrations into django-modeltranslation columns lose nothing, forwards and backwards.

A realistic data set (complete, partially filled and empty rows, HTML, unicode, maximum lengths, users with
every profile language) is written with the historical models of the state *before* the migrations. The test
then migrates forward, checks row counts and contents, migrates back and checks that every original column is
exactly as before, and finally migrates forward again (as a deployment after a rollback would).
"""

from __future__ import annotations

import datetime as dt
import itertools

import pytest
from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone, translation

BEFORE = [
    ("aktionen", "0017_remove_category_actions_aktionenliste_category"),
    ("artikel", "0012_category_title_de_category_title_en"),
    ("events", "0003_event_created_at"),
    ("forum", "0004_forumpost_category"),
    ("hall_of_fame", "0005_halloffamedata"),
    ("home", "0007_alter_benachrichtigung_date"),
    ("newsletter", "0002_newsletter_content_de_newsletter_content_en_and_more"),
    ("personals", "0017_usererweitert_newsletter"),
    ("petitions", "0027_alter_petition_created_at_alter_petition_creator"),
]

# Rows of each kind; large enough to exercise iteration, small enough for a quick test.
ROWS_PER_VARIANT = 3
LONG_TITLE = "Ä" * 100
HTML = '<p><strong>Fett</strong> &amp; <a href="https://example.org" rel="nofollow">Link</a> 🌍</p>'

# Original (pre-migration) columns of every model, compared before and after the round trip.
ORIGINAL_COLUMNS = {
    ("aktionen", "AktionenListe"): [
        "name",
        "name_en",
        "mengeBeschreibung",
        "mengeBeschreibung_en",
        "mengeBeschreibungSingular",
        "mengeBeschreibungSingular_en",
        "anmerkung",
        "anmerkung_en",
        "source",
        "source_en",
        "klimapunkte",
    ],
    ("aktionen", "Category"): ["name", "name_en"],
    ("artikel", "Artikel"): ["name_de", "name_en", "content_de", "content_en", "creator_id", "category_id"],
    ("artikel", "Category"): ["title", "title_de", "title_en"],
    ("events", "Event"): ["name", "description", "adress", "date_time", "duration", "creator_id"],
    ("forum", "ForumPost"): ["title", "content", "creator_id", "category_id"],
    ("forum", "Category"): ["title"],
    ("hall_of_fame", "HallOfFameEntry"): ["description_de", "description_en", "user_id"],
    ("hall_of_fame", "HallOfFameData"): ["to_do_de", "to_do_en", "weeks_count"],
    ("home", "Benachrichtigung"): ["benachrichtigung_de", "benachrichtigung_en", "url", "user_id"],
    ("newsletter", "Newsletter"): ["title", "content", "title_de", "title_en", "content_de", "content_en"],
    ("personals", "Level"): ["klimapunkte", "description", "description_en"],
    ("personals", "UserErweitert"): ["lang", "user_id"],
    ("petitions", "Petition"): ["title", "content", "title_de", "title_en", "content_de", "content_en", "goal"],
    ("petitions", "Update"): ["title", "content", "title_de", "title_en", "content_de", "content_en"],
    ("petitions", "Category"): ["title"],
}


# The old code already read these translation columns, so going back keeps the values filled in going forward.
FILLED_ONLY_FORWARD = {("newsletter", "Newsletter"), ("petitions", "Petition"), ("petitions", "Update")}


class Migrator:
    def __init__(self):
        self.executor = MigrationExecutor(connection)

    def migrate(self, targets):
        self.executor.loader.build_graph()
        self.executor.migrate(targets)
        self.executor.loader.build_graph()
        return self.executor.loader.project_state(targets).apps

    def latest(self):
        self.executor.loader.build_graph()
        return self.migrate(self.executor.loader.graph.leaf_nodes())


@pytest.fixture
def migrator(transactional_db):
    migrator = Migrator()
    yield migrator
    migrator.latest()  # leave the schema as every other test expects it


def snapshot(apps) -> dict[tuple[str, str], list[tuple]]:
    return {
        key: list(apps.get_model(*key).objects.order_by("pk").values_list(*columns))
        for key, columns in ORIGINAL_COLUMNS.items()
    }


def counts(apps) -> dict[tuple[str, str], int]:
    return {key: apps.get_model(*key).objects.count() for key in ORIGINAL_COLUMNS}


class RealisticData:
    """Writes the data set with the historical models and remembers the rows the assertions look at."""

    def __init__(self, apps):
        self.apps = apps
        self.counter = itertools.count(1)
        self.users = {lang: self._user(lang) for lang in ("de", "en", "fr")}  # "fr": a no longer supported code
        self.users["no_profile"] = self._user(None)

    def model(self, app_label, name):
        return self.apps.get_model(app_label, name)

    def _user(self, lang):
        user = self.model("auth", "User").objects.create(username=f"user{next(self.counter)}")
        if lang is not None:
            self.model("personals", "UserErweitert").objects.create(user=user, lang=lang)
        return user

    def create_all(self):
        self.actions()
        self.levels()
        self.articles()
        self.events()
        self.forum()
        self.hall_of_fame()
        self.notifications()
        self.newsletters()
        self.petitions()

    def actions(self):
        Category = self.model("aktionen", "Category")
        self.action_category = Category.objects.create(name="Mobilität", name_en="Mobility")
        Category.objects.create(name="Ernährung", name_en="")  # English never entered
        for index in range(ROWS_PER_VARIANT):
            self.model("aktionen", "AktionenListe").objects.create(
                name=f"Fahrrad {index}",
                name_en=f"Bike {index}" if index else "",
                klimapunkte=1.5 * index,
                mengeBeschreibung="Kilometer",
                mengeBeschreibung_en="kilometres",
                mengeBeschreibungSingular="Kilometer",
                mengeBeschreibungSingular_en="kilometre",
                anmerkung=HTML,
                anmerkung_en="",
                source="Quelle",
                source_en="Source",
                category=self.action_category if index else None,
            )

    def levels(self):
        Level = self.model("personals", "Level")
        Level.objects.create(klimapunkte=0, description="Keimling", description_en="Seedling")
        Level.objects.create(klimapunkte=100, description="Setzling", description_en="")

    def articles(self):
        Category = self.model("artikel", "Category")
        category = Category.objects.create(title="Wissen", title_de="Wissen", title_en="Knowledge")
        Category.objects.create(title="Alt", title_de=None, title_en=None)  # before modeltranslation was added
        Artikel = self.model("artikel", "Artikel")
        variants = [
            {"name_de": "Deutsch", "name_en": "English", "content_de": HTML, "content_en": "<p>en</p>"},
            {"name_de": "Nur Deutsch", "name_en": "", "content_de": "<p>de</p>", "content_en": ""},
            {"name_de": "", "name_en": "Only English", "content_de": "", "content_en": "<p>en</p>"},
            {"name_de": "", "name_en": "", "content_de": "", "content_en": ""},
            {"name_de": LONG_TITLE, "name_en": LONG_TITLE, "content_de": "x" * 10_000, "content_en": "y"},
        ]
        for variant, _ in itertools.product(variants, range(ROWS_PER_VARIANT)):
            Artikel.objects.create(creator=self.users["de"], category=category, **variant)

    def events(self):
        Event = self.model("events", "Event")
        for lang, user in self.users.items():
            Event.objects.create(
                name=f"Event {lang}",
                description=HTML,
                adress="Marienplatz 1, München",
                date_time=timezone.now() + dt.timedelta(days=3),
                duration=2.5,
                creator=user,
            )
        Event.objects.create(
            name="", description="", adress="", date_time=timezone.now(), duration=0, creator=self.users["en"]
        )

    def forum(self):
        Category = self.model("forum", "Category")
        category = Category.objects.create(title="Allgemein")
        Category.objects.create(title="")
        ForumPost = self.model("forum", "ForumPost")
        for lang, user in self.users.items():
            ForumPost.objects.create(title=f"Frage {lang}", content=HTML, creator=user, category=category)

    def hall_of_fame(self):
        Entry = self.model("hall_of_fame", "HallOfFameEntry")
        Entry.objects.create(user=self.users["de"], description_de="Platz 1", description_en="1st place")
        Entry.objects.create(user=self.users["en"], description_de="Nur deutsch", description_en="")
        self.model("hall_of_fame", "HallOfFameData").objects.create(weeks_count=2, to_do_de="Rad", to_do_en="Bike")

    def notifications(self):
        Notification = self.model("home", "Benachrichtigung")
        for lang, user in self.users.items():
            Notification.objects.create(
                user=user,
                benachrichtigung_de=f'Hallo {lang} <span class="emoji">&#x1F973;</span>',
                benachrichtigung_en=f"Hello {lang}" if lang != "fr" else "",
                url="/dashboard/",
            )
        Notification.objects.create(
            user=self.users["de"], benachrichtigung_de="ü" * 500, benachrichtigung_en="", url="/"
        )

    def newsletters(self):
        Newsletter = self.model("newsletter", "Newsletter")
        Newsletter.objects.create(
            title="Neu", content=HTML, title_de="Neu", title_en="New", content_de=HTML, content_en=HTML
        )
        Newsletter.objects.create(title="Alt", content="<p>alt</p>")  # created before the translation columns

    def petitions(self):
        Category = self.model("petitions", "Category")
        category = Category.objects.create(title="Verkehr")
        Petition = self.model("petitions", "Petition")
        for lang, user in self.users.items():
            Petition.objects.create(
                title=f"Alt {lang}", content="<p>alt</p>", goal=100, category=category, creator=user
            )
        Petition.objects.create(
            title="Neu",
            content="c",
            title_de="Neu",
            title_en="New",
            content_de="c",
            content_en="c",
            goal=10,
            category=category,
            creator=self.users["de"],
        )
        Petition.objects.create(
            title="Halb",
            content="c",
            title_de=None,
            title_en="Half",
            content_de=None,
            content_en=None,
            goal=10,
            category=category,
            creator=self.users["de"],
        )
        self.model("petitions", "Update").objects.create(title="Update", content="<p>u</p>")


@pytest.fixture
def migrated_data(migrator):
    """(before snapshot, before counts, migrator) with the realistic data migrated to the latest state."""
    apps = migrator.migrate(BEFORE)
    RealisticData(apps).create_all()
    before = snapshot(apps)
    before_counts = counts(apps)
    migrator.latest_apps = migrator.latest()
    return before, before_counts, migrator


def test_forward_migration_keeps_every_row(migrated_data):
    _before, before_counts, migrator = migrated_data
    assert counts(migrator.latest_apps) == before_counts


def test_hand_made_language_columns_become_modeltranslation_fields(migrated_data):
    from artikel.models import Artikel

    _before, _counts, migrator = migrated_data
    raw = migrator.latest_apps  # historical models: plain columns, no modeltranslation descriptors
    bases = {(a.name_de, a.name_en): a for a in raw.get_model("artikel", "Artikel").objects.all()}
    assert bases[("Deutsch", "English")].name == "English"  # base column = value in the fallback language
    assert bases[("Nur Deutsch", "")].name == "Nur Deutsch"
    assert bases[("", "Only English")].content == "<p>en</p>"
    assert bases[("", "")].name == ""
    assert bases[(LONG_TITLE, LONG_TITLE)].content_de == "x" * 10_000
    assert raw.get_model("hall_of_fame", "HallOfFameData").objects.get().to_do == "Bike"
    assert raw.get_model("home", "Benachrichtigung").objects.filter(benachrichtigung="ü" * 500).exists()

    articles = {(a.name_de, a.name_en): a for a in Artikel.objects.all()}
    with translation.override("en"):
        assert articles[("Nur Deutsch", "")].name == "Nur Deutsch"  # fallback instead of a blank title
    with translation.override("de"):
        assert articles[("", "Only English")].name == "Only English"
        assert articles[("Deutsch", "English")].name == "Deutsch"


def test_german_base_columns_move_into_german_translation_columns(migrated_data):
    from aktionen.models import AktionenListe, Category
    from personals.models import Level

    action = AktionenListe.objects.get(name_de="Fahrrad 0")
    assert (action.name_en, action.anmerkung_de, action.anmerkung_en) == ("", HTML, "")
    with translation.override("en"):
        assert action.name == "Fahrrad 0"  # English never entered: German instead of a blank
        assert AktionenListe.objects.get(name_de="Fahrrad 1").name == "Bike 1"
    assert set(Category.objects.values_list("name_de", "name_en")) == {("Mobilität", "Mobility"), ("Ernährung", "")}
    assert set(Level.objects.values_list("description_de", "description_en")) == {
        ("Keimling", "Seedling"),
        ("Setzling", ""),
    }


def test_single_language_content_is_stored_in_its_creators_language(migrated_data):
    from events.models import Event
    from forum.models import Category, ForumPost

    languages = {e.name: (e.name_de, e.name_en) for e in Event.objects.all()}
    assert languages["Event de"] == ("Event de", None)
    assert languages["Event en"] == (None, "Event en")
    assert languages["Event fr"] == ("Event fr", None)  # unsupported profile language: site language
    assert languages["Event no_profile"] == ("Event no_profile", None)
    assert languages[""] == (None, None)  # empty values stay empty instead of becoming ""
    assert ForumPost.objects.get(title_en="Frage en").content_en == HTML
    assert set(Category.objects.values_list("title_de", flat=True)) == {"Allgemein", None}


def test_already_registered_models_get_their_empty_columns_filled(migrated_data):
    from newsletter.models import Newsletter
    from petitions.models import Petition, Update

    assert Newsletter.objects.get(title_de="Alt").content_de == "<p>alt</p>"
    assert Newsletter.objects.get(title_de="Neu").title_en == "New"
    assert Petition.objects.get(title_en="Alt en").title_de is None
    assert Petition.objects.get(title_de="Alt de").content_de == "<p>alt</p>"
    half = Petition.objects.get(title_en="Half")
    assert (half.title_de, half.content_de) == (None, "c")  # filled per field, existing values untouched
    assert Update.objects.get().title_de == "Update"
    raw_category = migrated_data[2].latest_apps.get_model("artikel", "Category").objects.get(title="Alt")
    assert (raw_category.title_de, raw_category.title_en) == (None, None)  # article categories are not touched


def test_backward_migration_restores_every_original_column(migrated_data):
    before, before_counts, migrator = migrated_data
    apps = migrator.migrate(BEFORE)
    after = snapshot(apps)
    assert counts(apps) == before_counts
    for key, rows in before.items():
        if key in FILLED_ONLY_FORWARD:
            assert_values_kept(rows, after[key])
        else:
            assert after[key] == rows, key


def assert_values_kept(before_rows, after_rows):
    """Every value that existed is unchanged; columns that were empty may keep the text filled in forwards."""
    for before_row, after_row in zip(before_rows, after_rows, strict=True):
        for before_value, after_value in zip(before_row, after_row, strict=True):
            assert before_value is None or before_value == after_value


def test_backward_migration_fills_new_rows_for_the_old_code(migrator):
    """Content created after the deployment in one language still has every column the old code needs."""
    from artikel.models import Artikel
    from artikel.models import Category as ArtikelCategory
    from home.models import Benachrichtigung
    from personals.models import Level

    latest_apps = migrator.latest()
    user = User.objects.create(username="new")
    category = ArtikelCategory.objects.create(title_de="Neu")
    Artikel.objects.create(name_de="Neu", content_de="<p>neu</p>", creator=user, category=category)
    Benachrichtigung.objects.create(user=user, benachrichtigung_en="Only English", url="/")
    Level.objects.create(klimapunkte=5, description_de="Neu")
    from events.models import Event

    event = Event.objects.create(
        name_en="Cleanup", description_en="<p>en</p>", adress="a", date_time=timezone.now(), duration=1, creator=user
    )
    latest_apps.get_model("events", "Event").objects.filter(pk=event.pk).update(
        name="stale"
    )  # raw base column out of date (e.g. written by an old worker)

    apps = migrator.migrate(BEFORE)
    restored = apps.get_model("events", "Event").objects.get()
    assert (restored.name, restored.description) == ("Cleanup", "<p>en</p>")
    article = apps.get_model("artikel", "Artikel").objects.get()
    assert (article.name_de, article.name_en, article.content_en) == ("Neu", "Neu", "<p>neu</p>")
    notification = apps.get_model("home", "Benachrichtigung").objects.get()
    assert notification.benachrichtigung_de == "Only English"
    level = apps.get_model("personals", "Level").objects.get()
    assert (level.description, level.description_en) == ("Neu", "Neu")


def test_migrating_forward_again_after_a_rollback_gives_the_same_result(migrated_data):
    from artikel.models import Artikel

    _before, _counts, migrator = migrated_data
    expected = sorted(Artikel.objects.values_list("name", "name_de", "name_en"))
    migrator.migrate(BEFORE)
    migrator.latest()
    assert sorted(Artikel.objects.values_list("name", "name_de", "name_en")) == expected
