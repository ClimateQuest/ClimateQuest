"""Articles, events, forum and petitions share the same patterns (overview, detail, comments, edit)."""

import datetime
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from artikel.models import Answer as ArtikelAnswer
from artikel.models import Artikel
from artikel.models import Category as ArtikelCategory
from artikel.models import Comment as ArtikelComment
from core.all_messages import all_messages
from events.models import Answer as EventAnswer
from events.models import Event, Question
from forum.models import Answer as ForumAnswer
from forum.models import Category as ForumCategory
from forum.models import ForumPost
from home.models import Benachrichtigung
from petitions.models import Category as PetitionCategory
from petitions.models import Comment as PetitionComment
from petitions.models import Petition, Update
from tests.conftest import flash
from tests.wizard_helpers import wizard_data, wizard_messages

pytestmark = pytest.mark.usefixtures("no_push")


def msg(key):
    return str(all_messages[key])


# ======================================= articles =======================================


@pytest.fixture
def artikel_category(db):
    return ArtikelCategory.objects.create(title="Klima")


@pytest.fixture
def artikel(user, artikel_category):
    return Artikel.objects.create(
        name_de="Alpha",
        name_en="Alpha en",
        content_de="<p>de</p>",
        content_en="<p>en</p>",
        creator=user,
        category=artikel_category,
    )


def artikel_form(languages=("de", "en"), name="N", content="<p>d</p>", **details):
    texts = {
        code: {"name": f"{name} {code}" if name and code != "de" else name, "content": content} for code in languages
    }
    return wizard_data(texts, **{"is_truth": "on", "category": ArtikelCategory.objects.get().pk, **details})


def test_artikel_overview_get(client, artikel, django_assert_max_num_queries):
    with django_assert_max_num_queries(6):
        response = client.get("/artikel/artikel_overview/")
    assert list(response.context["artikel"]) == [artikel]


def test_artikel_overview_queries_do_not_grow(client, user, other, artikel_category, django_assert_max_num_queries):
    for i in range(12):
        a = Artikel.objects.create(
            name_de=f"A{i}", name_en=f"A{i}", content_de="c", content_en="c", creator=user, category=artikel_category
        )
        a.like.add(other)
    with django_assert_max_num_queries(6):
        client.get("/artikel/artikel_overview/")


@pytest.mark.parametrize(
    "order, keyword, expected",
    [
        ("Name", "", ["Alpha", "Beta"]),
        ("Name", "bet", ["Beta"]),
        ("Ersteller", "bob", ["Beta"]),
        ("Zuletzt bearbeitet", "", ["Alpha", "Beta"]),
        ("Zuletzt bearbeitet", "1999", []),
        ("Likes", "", ["Beta", "Alpha"]),
        ("Likes", "1", ["Beta"]),
        ("unknown", "", ["Alpha", "Beta"]),
    ],
)
def test_artikel_overview_post(client, user, other, artikel, artikel_category, order, keyword, expected):
    beta = Artikel.objects.create(
        name_de="Beta", name_en="Beta", content_de="c", content_en="c", creator=other, category=artikel_category
    )
    beta.like.add(user)
    response = client.post("/artikel/artikel_overview/", {"category": "", "order_by": order, "search_keyword": keyword})
    assert [a.name_de for a in response.context["artikel"]] == expected


def test_artikel_overview_mine_and_liked(logged_in, user, other, artikel, artikel_category):
    other_artikel = Artikel.objects.create(
        name_de="Zed", name_en="Zed", content_de="c", content_en="c", creator=other, category=artikel_category
    )
    other_artikel.like.add(user)
    mine = logged_in.post("/artikel/artikel_overview/", {"category": "", "order_by": "von mir erstellte Artikel"})
    assert [a.name_de for a in mine.context["artikel"]] == ["Alpha"]
    liked = logged_in.post("/artikel/artikel_overview/", {"category": "", "order_by": "von mir gelikte Artikel"})
    assert [a.name_de for a in liked.context["artikel"]] == ["Zed"]
    other_category = ArtikelCategory.objects.create(title="Other")
    wrong_category = logged_in.post(
        "/artikel/artikel_overview/", {"category": other_category.pk, "order_by": "von mir gelikte Artikel"}
    )
    assert list(wrong_category.context["artikel"]) == []
    assert wrong_category.context["category"] == other_category


@pytest.mark.parametrize("order", ["von mir erstellte Artikel", "von mir gelikte Artikel"])
def test_artikel_overview_personal_filters_for_anonymous_users(client, artikel, order):
    response = client.post("/artikel/artikel_overview/", {"category": "", "order_by": order})
    assert response.status_code == 200
    assert list(response.context["artikel"]) == []


def test_artikel_overview_english_and_invalid_like_search(en_client, artikel):
    response = en_client.post(
        "/artikel/artikel_overview/", {"category": artikel.category_id, "order_by": "Name", "search_keyword": "en"}
    )
    assert [a.name_en for a in response.context["artikel"]] == ["Alpha en"]
    response = en_client.post(
        "/artikel/artikel_overview/", {"category": "", "order_by": "Likes", "search_keyword": "abc"}
    )
    assert flash(response) == [msg("likes_search_keyword_not_a_number")]


def test_add_artikel(logged_in, user, artikel_category):
    page = logged_in.get("/artikel/add_artikel/")
    assert page.status_code == 200
    assert page.context["wizard"].selected_languages == ["de"]  # the visitor's language is preselected
    response = logged_in.post("/artikel/add_artikel/", artikel_form(content="<p>hi</p><script>x</script>"))
    created = Artikel.objects.get()
    assert response.url == created.get_absolute_url()
    assert created.creator == user and "<script" not in created.content_de and "<script" not in created.content_en
    assert (created.name_de, created.name_en, created.category) == ("N", "N en", artikel_category)


def test_add_artikel_in_one_language_only(logged_in, artikel_category):
    logged_in.post("/artikel/add_artikel/", artikel_form(languages=("en",), name="Only"))
    created = Artikel.objects.get()
    assert (created.name_en, created.name_de, created.content_de) == ("Only en", None, None)


@pytest.mark.parametrize(
    "form, expected",
    [
        (lambda: artikel_form(is_truth=None), [msg("not_is_truth")]),
        (lambda: artikel_form(name=""), ["Dieses Feld ist zwingend erforderlich."] * 2),
        (lambda: artikel_form(languages=("de",), name="x" * 101), ["Bitte sicherstellen, dass der Wert"]),
        (lambda: artikel_form(category="999"), ["Bitte eine gültige Auswahl treffen."]),
        (lambda: artikel_form(content="<p><br></p>"), ["Dieses Feld ist zwingend erforderlich."] * 2),
        (lambda: artikel_form(languages=()), ["Wähle mindestens eine Sprache aus."]),
    ],
)
def test_add_artikel_errors(logged_in, artikel_category, form, expected):
    response = logged_in.post("/artikel/add_artikel/", form())
    assert response.status_code == 200
    messages = wizard_messages(response)
    assert len(messages) == len(expected)
    assert all(text.startswith(start) for text, start in zip(messages, expected, strict=True))
    assert not Artikel.objects.exists()


def test_add_artikel_errors_name_their_step_and_language(logged_in, artikel_category):
    response = logged_in.post("/artikel/add_artikel/", artikel_form(languages=("de", "en"), name=""))
    wizard = response.context["wizard"]
    steps = {step.key: step.number for step in wizard.steps}
    assert [(error.step, error.step_title) for error in wizard.errors] == [
        (steps["en"], "English"),
        (steps["de"], "Deutsch"),
    ]
    assert wizard.first_error_step == "en"
    assert str(wizard.errors[0]).startswith(f"Schritt {steps['en']} (English): Name:")
    assert wizard.translation_forms["de"]["content"].value() == "<p>d</p>"  # nothing typed is lost


def test_add_artikel_missing_fields_does_not_crash(logged_in, artikel_category):
    response = logged_in.post("/artikel/add_artikel/", {"is_truth": "on", "category": artikel_category.pk})
    assert wizard_messages(response) == ["Wähle mindestens eine Sprache aus."]


def test_edit_artikel(logged_in, artikel, other):
    page = logged_in.get(f"/artikel/edit_artikel/{artikel.id}")
    assert page.status_code == 200
    wizard = page.context["wizard"]
    assert sorted(wizard.selected_languages) == ["de", "en"]  # all stored languages are preselected and prefilled
    assert wizard.translation_forms["en"].initial == {"name": "Alpha en", "content": "<p>en</p>"}
    response = logged_in.post(
        f"/artikel/edit_artikel/{artikel.id}", {"edit_artikel": "1", **artikel_form(languages=("de",), name="Changed")}
    )
    artikel.refresh_from_db()
    assert (artikel.name_de, artikel.name_en) == ("Changed", None)  # a language that is no longer chosen is removed
    assert flash(response)[-1] == msg("successfully_edited_artikel")
    bad = logged_in.post(f"/artikel/edit_artikel/{artikel.id}", {"edit_artikel": "1", **artikel_form(name="")})
    assert bad.status_code == 200 and wizard_messages(bad)
    deleted = logged_in.post(f"/artikel/edit_artikel/{artikel.id}", {"delete_artikel": "1"})
    assert deleted.url == "/artikel/artikel_overview/"
    assert not Artikel.objects.exists()


def test_edit_artikel_permissions(logged_in, other, artikel_category):
    foreign = Artikel.objects.create(
        name_de="F", name_en="F", content_de="c", content_en="c", creator=other, category=artikel_category
    )
    response = logged_in.post(f"/artikel/edit_artikel/{foreign.id}", {"delete_artikel": "1"})
    assert flash(response) == [msg("not_authorized_to_visit")]
    assert Artikel.objects.filter(id=foreign.id).exists()
    assert flash(logged_in.get("/artikel/edit_artikel/999"))[-1] == msg("artikel_not_existing")


def test_artikel_detail_and_comments(logged_in, user, other, artikel, django_assert_max_num_queries):
    comment = ArtikelComment.objects.create(comment="c", user=other)
    comment.answers.add(ArtikelAnswer.objects.create(answer="a", user=user))
    artikel.comments.add(comment)
    with django_assert_max_num_queries(12):
        response = logged_in.get(artikel.get_absolute_url())
    assert response.context["has_liked"] is False
    response = logged_in.post(f"/artikel/artikel_detail/{artikel.id}", {"add_comment": "1", "comment": "  hello  "})
    assert flash(response)[-1] == msg("successfully_asked_comment")
    assert artikel.comments.filter(comment="hello").exists()
    response = logged_in.post(
        f"/artikel/artikel_detail/{artikel.id}", {"answer_comment": "1", "comment_id": comment.id, "answer": "reply"}
    )
    assert flash(response)[-1] == msg("successfully_answered_comment")
    assert comment.answers.count() == 2


def test_artikel_detail_validation(logged_in, artikel, other):
    assert flash(logged_in.post(f"/artikel/artikel_detail/{artikel.id}", {"add_comment": "1", "comment": "  "}))[
        -1
    ] == msg("missing_required_inputs")
    assert flash(logged_in.post(f"/artikel/artikel_detail/{artikel.id}", {"add_comment": "1"}))[-1] == msg(
        "missing_required_inputs"
    )
    foreign_comment = ArtikelComment.objects.create(comment="elsewhere", user=other)
    response = logged_in.post(
        f"/artikel/artikel_detail/{artikel.id}",
        {"answer_comment": "1", "comment_id": foreign_comment.id, "answer": "x"},
    )
    assert response.url == artikel.get_absolute_url()
    assert flash(response)[-1] == msg("internal_error")
    assert not foreign_comment.answers.exists()
    for comment_id in ("999", "abc", ""):
        response = logged_in.post(
            f"/artikel/artikel_detail/{artikel.id}", {"answer_comment": "1", "comment_id": comment_id, "answer": "x"}
        )
        assert flash(response)[-1] == msg("internal_error")
    own = ArtikelComment.objects.create(comment="own", user=other)
    artikel.comments.add(own)
    response = logged_in.post(
        f"/artikel/artikel_detail/{artikel.id}", {"answer_comment": "1", "comment_id": own.id, "answer": ""}
    )
    assert flash(response)[-1] == msg("missing_required_inputs")


def test_artikel_detail_anonymous_and_missing(client, artikel):
    assert (
        client.post(f"/artikel/artikel_detail/{artikel.id}", {"add_comment": "1", "comment": "hi"}).status_code == 200
    )
    assert not artikel.comments.exists()
    response = client.get("/artikel/artikel_detail/999")
    assert flash(response) == [msg("artikel_not_existing")]


def test_artikel_detail_unknown_post(logged_in, artikel):
    assert logged_in.post(f"/artikel/artikel_detail/{artikel.id}", {"foo": "1"}).status_code == 200


def test_artikel_moderation(client, staff, artikel):
    client.force_login(staff)
    url = f"/artikel/artikel_detail/{artikel.id}"
    assert flash(client.post(url, {"verify": "1"}))[-1] == msg("successfully_verified_article")
    artikel.refresh_from_db()
    assert artikel.verified
    assert flash(client.post(url, {"verify": "1"}))[-1] == msg("successfully_unverified_article")
    assert flash(client.post(url, {"block": "1"}))[-1] == msg("successfully_blocked_article")
    artikel.refresh_from_db()
    assert artikel.blocked and artikel.msg_if_wrong is None  # the generic, translated message is shown
    assert "Dieser Artikel enthält Fake News" in client.get(artikel.get_absolute_url()).content.decode()
    assert flash(client.post(url, {"block": "1"}))[-1] == msg("successfully_unblocked_article")
    client.post(url, {"block": "1", "block_msg": "wrong!"})
    artikel.refresh_from_db()
    assert artikel.msg_if_wrong == "wrong!"
    client.post(url, {"verify": "1"})
    artikel.refresh_from_db()
    assert artikel.verified and not artikel.blocked


def test_non_staff_cannot_moderate(logged_in, artikel):
    logged_in.post(f"/artikel/artikel_detail/{artikel.id}", {"verify": "1"})
    artikel.refresh_from_db()
    assert not artikel.verified


def test_like_artikel(client, user, other, artikel):
    client.force_login(other)
    assert flash(client.get(f"/artikel/add_like/{artikel.id}"))[-1] == msg("successfully_added_like")
    assert client.get(artikel.get_absolute_url()).context["has_liked"] is True
    assert flash(client.get(f"/artikel/add_like/{artikel.id}"))[-1] == msg("successfully_removed_like")
    client.force_login(user)
    assert flash(client.get(f"/artikel/add_like/{artikel.id}"))[-1] == msg("not_allowed_to_like_own_article")
    assert flash(client.get("/artikel/add_like/999"))[-1] == msg("artikel_not_existing")


def test_artikel_model(artikel, other):
    artikel.like.add(other)
    assert artikel.like_count() == 1
    assert str(artikel) == "Alpha" and str(artikel.category) == "Klima"
    artikel.verified, artikel.msg_if_wrong = True, "wrong"
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        artikel.clean()
    artikel.msg_if_wrong = None
    artikel.clean()
    assert str(ArtikelComment(comment="c")) == "c" and str(ArtikelAnswer(answer="a")) == "a"


# ======================================= events =======================================


def future(days=3):
    return (timezone.now() + datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M")


def event_form(languages=("de",), name="Cleanup", description="<p>d</p>", **details):
    texts = {code: {"name": name, "description": description} for code in languages}
    defaults = {"is_truth": "on", "date_time": future(), "duration": "2.5", "adress": "Park"}
    return wizard_data(texts, **{**defaults, **details})


@pytest.fixture
def event(user):
    return Event.objects.create(
        name="Cleanup",
        description="<p>d</p>",
        adress="Park",
        date_time=timezone.now() + datetime.timedelta(days=5),
        duration=2,
        creator=user,
    )


def test_events_overview(client, user, other, event, django_assert_max_num_queries):
    past = Event.objects.create(
        name="Old",
        description="d",
        adress="a",
        date_time=timezone.now() - datetime.timedelta(days=5),
        duration=1,
        creator=other,
    )
    event.participants.add(other)
    with django_assert_max_num_queries(6):
        response = client.get("/events/overview/")
    assert list(response.context["events"]) == [event]
    response = client.post("/events/overview/", {"order_by": "Name", "past_events_visible": "on"})
    assert [e.name for e in response.context["events"]] == ["Cleanup", "Old"]
    assert response.context["events"][1] == past


@pytest.mark.parametrize(
    "order, keyword, expected",
    [
        ("Name", "", ["Alpha", "Beta"]),
        ("Datum", "", ["Alpha", "Beta"]),
        ("Dauer", "", ["Alpha", "Beta"]),
        ("Adresse", "Hafen", ["Beta"]),
        ("Ersteller", "bob", ["Beta"]),
        ("Teilnehmeranzahl", "", ["Beta", "Alpha"]),
        ("Teilnehmeranzahl", "1", ["Beta"]),
        ("whatever", "", ["Alpha", "Beta"]),
    ],
)
def test_events_overview_post(client, user, other, order, keyword, expected):
    start = timezone.now() + datetime.timedelta(days=5)
    Event.objects.create(name="Alpha", description="d", adress="Park", date_time=start, duration=1, creator=user)
    beta = Event.objects.create(
        name="Beta",
        description="d",
        adress="Hafen",
        date_time=start + datetime.timedelta(days=1),
        duration=2,
        creator=other,
    )
    beta.participants.add(user)
    response = client.post("/events/overview/", {"order_by": order, "search_keyword": keyword})
    assert [e.name for e in response.context["events"]] == expected


def test_events_overview_personal_filters(logged_in, user, other, event):
    foreign = Event.objects.create(
        name="Foreign",
        description="d",
        adress="a",
        date_time=timezone.now() + datetime.timedelta(days=5),
        duration=1,
        creator=other,
    )
    foreign.participants.add(user)
    mine = logged_in.post("/events/overview/", {"order_by": "von mir erstellte Events"})
    assert [e.name for e in mine.context["events"]] == ["Cleanup"]
    joined = logged_in.post("/events/overview/", {"order_by": "Events, bei denen ich Teilnehmer bin"})
    assert [e.name for e in joined.context["events"]] == ["Foreign"]


@pytest.mark.parametrize("order", ["von mir erstellte Events", "Events, bei denen ich Teilnehmer bin"])
def test_events_overview_personal_filters_anonymous(client, event, order):
    response = client.post("/events/overview/", {"order_by": order})
    assert response.status_code == 200 and list(response.context["events"]) == []


def test_events_overview_invalid_participant_search(client, event):
    response = client.post("/events/overview/", {"order_by": "Teilnehmeranzahl", "search_keyword": "x"})
    assert flash(response) == [msg("teilnehmeranzahl_search_keyword_not_a_number")]


def test_event_detail_participation_and_questions(client, user, other, event):
    client.force_login(other)
    url = event.get_absolute_url()
    assert client.get(url).status_code == 200
    assert flash(client.post(url, {"become_member": "1"}))[-1] == msg("joined_event")
    assert event.participants.filter(id=other.id).exists()
    assert flash(client.post(url, {"become_member": "1"}))[-1] == msg("left_event")
    assert flash(client.post(url, {"ask_question": "1", "question": " why? "}))[-1] == msg(
        "successfully_asked_question"
    )
    question = Question.objects.get()
    assert question.question == "why?"
    assert flash(client.post(url, {"ask_question": "1", "question": ""}))[-1] == msg("missing_required_inputs")
    assert flash(client.post(url, {"answer_question": "1", "question_id": question.id, "answer": "because"}))[
        -1
    ] == msg("successfully_answered_question")
    assert flash(client.post(url, {"answer_question": "1", "question_id": question.id, "answer": ""}))[-1] == msg(
        "missing_required_inputs"
    )
    assert flash(client.post(url, {"answer_question": "1", "question_id": "999", "answer": "x"}))[-1] == msg(
        "internal_error"
    )
    client.force_login(user)
    assert flash(client.post(url, {"become_member": "1"}))[-1] == msg("event__user_is_creator")
    assert client.post(url, {"foo": "1"}).status_code == 200


def test_event_detail_anonymous_cannot_participate(client, event):
    response = client.post(event.get_absolute_url(), {"become_member": "1"})
    assert response.status_code == 200
    assert not event.participants.exists()
    assert client.post(event.get_absolute_url(), {"ask_question": "1", "question": "x"}).status_code == 200
    assert not Question.objects.exists()
    assert flash(client.get("/events/detail/999/"))[-1] == msg("event_not_existing")


def test_event_answer_must_belong_to_event(logged_in, event, other):
    foreign = Question.objects.create(question="q", user=other)
    response = logged_in.post(
        event.get_absolute_url(), {"answer_question": "1", "question_id": foreign.id, "answer": "x"}
    )
    assert flash(response)[-1] == msg("internal_error")
    assert not foreign.answers.exists()


def test_add_event(logged_in, user):
    assert logged_in.get("/events/add/").status_code == 200
    response = logged_in.post("/events/add/", event_form(description="<p>x</p><script>y</script>"))
    event = Event.objects.get()
    assert response.url == event.get_absolute_url()
    assert (event.creator, event.duration) == (user, 2.5)
    assert "<script" not in event.description


@pytest.mark.parametrize(
    "overrides, expected",
    [
        ({"is_truth": None}, msg("not_is_truth")),
        ({"name": ""}, "Dieses Feld ist zwingend erforderlich."),
        ({"name": "x" * 101}, "Bitte sicherstellen, dass der Wert aus höchstens 100 Zeichen besteht."),
        ({"date_time": "garbage"}, msg("invalid_date")),
        ({"date_time": "2000-01-01T10:00"}, msg("date_must_be_tomorrow")),
        ({"duration": "abc"}, msg("invalid_duration")),
        ({"duration": "-1"}, msg("invalid_duration")),
        ({"duration": "nan"}, msg("invalid_duration")),
    ],
)
def test_add_event_errors(logged_in, overrides, expected):
    response = logged_in.post("/events/add/", event_form(**overrides))
    assert wizard_messages(response)[0].startswith(expected.rstrip("."))
    assert not Event.objects.exists()


def test_event_date_is_entered_in_the_users_time_zone(logged_in, user):
    user.usererweitert.time_zone = "America/New_York"
    user.usererweitert.save()
    start = (timezone.now() + datetime.timedelta(days=3)).astimezone(ZoneInfo("America/New_York"))
    logged_in.post("/events/add/", event_form(date_time=start.strftime("%Y-%m-%dT%H:%M")))
    assert Event.objects.get().date_time == start.replace(second=0, microsecond=0)


def test_edit_event(logged_in, other, event):
    event.participants.add(other)
    page = logged_in.get(f"/events/edit/{event.id}/")
    assert page.status_code == 200
    assert page.context["wizard"].details_form["adress"].value() == "Park"
    response = logged_in.post(f"/events/edit/{event.id}/", {"edit": "1", **event_form(name="Renamed")})
    assert flash(response)[-1] == msg("successfully_edited_event")
    event.refresh_from_db()
    assert event.name == "Renamed"
    assert "Renamed" in Benachrichtigung.objects.get(user=other).benachrichtigung_de
    bad = logged_in.post(f"/events/edit/{event.id}/", {"edit": "1", **event_form(name="")})
    assert response.url == event.get_absolute_url() and wizard_messages(bad)
    deleted = logged_in.post(f"/events/edit/{event.id}/", {"delete": "1"})
    assert deleted.url == "/events/overview/"
    assert not Event.objects.exists()
    assert Benachrichtigung.objects.filter(user=other).count() == 2


def test_edit_event_keeps_an_unchanged_date_that_is_now_close(logged_in, event):
    event.date_time = timezone.now() + datetime.timedelta(hours=2)
    event.save()
    unchanged = timezone.localtime(event.date_time).strftime("%Y-%m-%dT%H:%M")
    response = logged_in.post(f"/events/edit/{event.id}/", event_form(name="Renamed", date_time=unchanged))
    assert response.status_code == 302
    event.refresh_from_db()
    assert event.name == "Renamed"


def test_edit_event_permissions(logged_in, other, event):
    event.creator = other
    event.save()
    assert flash(logged_in.get(f"/events/edit/{event.id}/"))[-1] == msg("not_authorized_to_visit")
    response = logged_in.get("/events/edit/999/")
    assert response.status_code == 302 and flash(response)[-1] == msg("event_not_existing")


def test_event_model(event, other):
    event.participants.add(other)
    assert event.participants_count == 1
    assert str(event) == "Cleanup"
    assert str(Question(question="q")) == "q" and str(EventAnswer(answer="a")) == "a"


# ======================================= forum =======================================


@pytest.fixture
def forum_category(db):
    return ForumCategory.objects.create(title="Allgemein")


@pytest.fixture
def post(user, forum_category):
    return ForumPost.objects.create(title="Frage", content="<p>q</p>", creator=user, category=forum_category)


def test_forum_overview(client, post, django_assert_max_num_queries):
    with django_assert_max_num_queries(6):
        response = client.get("/forum/forum_overview/")
    assert list(response.context["forum_posts"]) == [post]


def test_forum_overview_query_count_with_answers(client, user, other, forum_category, django_assert_max_num_queries):
    for i in range(10):
        p = ForumPost.objects.create(title=f"P{i}", content="c", creator=other, category=forum_category)
        ForumAnswer.objects.create(content="a", creator=user, forum_post=p)
    client.force_login(user)
    with django_assert_max_num_queries(8):
        client.get("/forum/forum_overview/")


@pytest.mark.parametrize(
    "order, keyword, expected",
    [
        ("Titel", "", ["Frage", "Zweite"]),
        ("Titel", "zwei", ["Zweite"]),
        ("Ersteller", "bob", ["Zweite"]),
        ("Erstellt am", "", ["Zweite", "Frage"]),
        ("Erstellt am", "1999", []),
        (None, "", ["Frage", "Zweite"]),
    ],
)
def test_forum_overview_post(client, user, other, post, forum_category, order, keyword, expected):
    ForumPost.objects.create(
        title="Zweite",
        content="c",
        creator=other,
        category=forum_category,
        date_time=timezone.now() + datetime.timedelta(days=1),
    )
    data = {"category": "Alle", "search_keyword": keyword}
    if order:
        data["order_by"] = order
    response = client.post("/forum/forum_overview/", data)
    assert [p.title for p in response.context["forum_posts"]] == expected


def test_forum_overview_personal_filters(logged_in, user, other, post, forum_category):
    foreign = ForumPost.objects.create(title="Fremd", content="c", creator=other, category=forum_category)
    ForumAnswer.objects.create(content="a", creator=user, forum_post=foreign)
    mine = logged_in.post(
        "/forum/forum_overview/", {"category": forum_category.pk, "order_by": "von mir erstellte Posts"}
    )
    assert [p.title for p in mine.context["forum_posts"]] == ["Frage"]
    answered = logged_in.post("/forum/forum_overview/", {"category": "Alle", "order_by": "von mir beantwortete Posts"})
    assert [p.title for p in answered.context["forum_posts"]] == ["Fremd"]


@pytest.mark.parametrize("order", ["von mir erstellte Posts", "von mir beantwortete Posts"])
def test_forum_overview_personal_filters_anonymous(client, post, order):
    response = client.post("/forum/forum_overview/", {"category": "Alle", "order_by": order})
    assert response.status_code == 200 and list(response.context["forum_posts"]) == []


def forum_form(languages=("de",), title="T", content="<p>c</p>", **details):
    texts = {code: {"title": title, "content": content} for code in languages}
    return wizard_data(texts, **{"is_truth": "on", "category": ForumCategory.objects.get().pk, **details})


def test_add_forum_post_sanitizes_content(logged_in, user, forum_category):
    assert logged_in.get("/forum/add_forum_post/").status_code == 200
    response = logged_in.post(
        "/forum/add_forum_post/",
        forum_form(content="<p>ok</p><script>alert(1)</script><img src=x onerror=alert(1)>"),
    )
    created = ForumPost.objects.get()
    assert response.url == created.get_absolute_url()
    assert "<script" not in created.content and "onerror" not in created.content
    assert "<p>ok</p>" in created.content


@pytest.mark.parametrize(
    "overrides, expected",
    [
        ({"is_truth": None}, msg("not_is_truth")),
        ({"category": "999"}, "Bitte eine gültige Auswahl treffen."),
        ({"title": ""}, "Dieses Feld ist zwingend erforderlich."),
        ({"content": ""}, "Dieses Feld ist zwingend erforderlich."),
        ({"title": "x" * 101}, "Bitte sicherstellen, dass der Wert aus höchstens 100 Zeichen besteht."),
    ],
)
def test_add_forum_post_errors(logged_in, forum_category, overrides, expected):
    response = logged_in.post("/forum/add_forum_post/", forum_form(**overrides))
    assert response.status_code == 200
    assert wizard_messages(response)[0].startswith(expected.split(" Dies ist")[0].rstrip("."))
    assert not ForumPost.objects.exists()


def test_edit_forum_post_adds_a_language(logged_in, post, other):
    url = f"/forum/edit_forum_post/{post.id}/"
    assert logged_in.get(url).context["wizard"].selected_languages == ["de"]
    response = logged_in.post(url, forum_form(languages=("de", "en"), title="Question"))
    assert flash(response)[-1] == msg("successfully_edited_post")
    post.refresh_from_db()
    assert (post.title_de, post.title_en) == ("Question", "Question")
    assert logged_in.post(url, forum_form(title="")).status_code == 200
    logged_in.force_login(other)
    assert flash(logged_in.get(url))[-1] == msg("post_not_found")


def test_post_detail_and_answer(logged_in, user, other, post):
    client = logged_in
    client.force_login(other)
    assert client.get(post.get_absolute_url()).status_code == 200
    response = client.post(post.get_absolute_url(), {"is_truth": "on", "content": "<p>a</p><script>x</script>"})
    assert response.url == post.get_absolute_url()
    answer = ForumAnswer.objects.get()
    assert "<script" not in answer.content
    assert Benachrichtigung.objects.get(user=user).benachrichtigung_de == "Deine Forumsfrage wurde beantwortet"
    assert flash(client.post(post.get_absolute_url(), {"content": "x"}))[-1] == msg("not_is_truth")
    assert flash(client.post(post.get_absolute_url(), {"is_truth": "on", "content": ""}))[-1] == msg(
        "missing_required_inputs"
    )
    assert str(answer) == "Antwort von bob auf Frage"


@pytest.mark.parametrize("content", ["<p><br></p>", "<p>  </p>", "<p>&nbsp;</p>", "<script></script>", "   "])
def test_post_detail_rejects_an_answer_without_visible_text(logged_in, post, content):
    response = logged_in.post(post.get_absolute_url(), {"is_truth": "on", "content": content})
    assert flash(response)[-1] == msg("missing_required_inputs")
    assert not ForumAnswer.objects.exists() and not Benachrichtigung.objects.exists()


def test_post_detail_anonymous_and_missing(client, post):
    assert client.post(post.get_absolute_url(), {"is_truth": "on", "content": "x"}).status_code == 200
    assert not ForumAnswer.objects.exists()
    assert flash(client.get("/forum/post_detail/999/"))[-1] == msg("post_not_found")


def test_forum_models(post, forum_category):
    assert str(post) == "Frage" and str(forum_category) == "Allgemein"


# ======================================= petitions =======================================


@pytest.fixture
def petition_category(db):
    return PetitionCategory.objects.create(title="Umwelt")


@pytest.fixture
def petition(user, petition_category):
    return Petition.objects.create(
        title_de="Rettet",
        title_en="Save",
        content_de="<p>c</p>",
        content_en="<p>c</p>",
        goal=10,
        creator=user,
        category=petition_category,
    )


def petition_form(languages=("de", "en"), title="T", content="<p>c</p>", **details):
    texts = {code: {"title": title, "content": content} for code in languages}
    defaults = {"is_truth": "on", "goal": "25", "category": PetitionCategory.objects.get().pk}
    return wizard_data(texts, **{**defaults, **details})


def test_add_petition(logged_in, user, petition_category):
    assert logged_in.get("/petitions/add_petition/").status_code == 200
    response = logged_in.post("/petitions/add_petition/", petition_form(content="<p>x</p><script>y</script>"))
    created = Petition.objects.get()
    assert response.url == created.get_absolute_url()
    assert created.goal == 25 and "<script" not in created.content_de


@pytest.mark.parametrize(
    "overrides, key",
    [
        ({"is_truth": None}, "not_is_truth"),
        ({"goal": "abc"}, "goal_not_a_number"),
        ({"goal": "9"}, "goal_too_small"),
        ({"goal": "99999999999"}, "goal_too_big"),
    ],
)
def test_add_petition_errors(logged_in, petition_category, overrides, key):
    response = logged_in.post("/petitions/add_petition/", petition_form(**overrides))
    assert wizard_messages(response) == [msg(key)]
    assert not Petition.objects.exists()


def test_add_petition_requires_texts_and_a_category(logged_in, petition_category):
    response = logged_in.post("/petitions/add_petition/", petition_form(title="", category="999"))
    assert [error.step_key for error in response.context["wizard"].errors] == ["en", "de", "details"]
    assert not Petition.objects.exists()


def test_petition_detail_sign_and_comment(client, user, other, petition, django_assert_max_num_queries):
    client.force_login(other)
    url = petition.get_absolute_url()
    with django_assert_max_num_queries(14):
        assert client.get(url).status_code == 200
    assert flash(client.post(url, {"sign": "1"}))[-1] == msg("petition_signed")
    assert petition.signs.filter(id=other.id).exists()
    assert flash(client.post(url, {"sign": "1"}))[-1] == msg("petition_unsigned")
    assert flash(client.post(url, {"add_comment": "1", "comment": "great"}))[-1] == msg("successfully_asked_comment")
    comment = petition.comments.get()
    assert flash(client.post(url, {"add_comment": "1", "comment": ""}))[-1] == msg("missing_required_inputs")
    assert flash(client.post(url, {"answer_comment": "1", "comment_id": comment.id, "answer": "thx"}))[-1] == msg(
        "successfully_answered_comment"
    )
    assert flash(client.post(url, {"answer_comment": "1", "comment_id": comment.id, "answer": ""}))[-1] == msg(
        "missing_required_inputs"
    )
    response = client.post(url, {"answer_comment": "1", "comment_id": "999", "answer": "x"})
    assert response.url == url and flash(response)[-1] == msg("internal_error")
    assert client.post(url, {"foo": "1"}).status_code == 200


def test_petition_detail_anonymous_and_missing(client, petition):
    assert client.post(petition.get_absolute_url(), {"sign": "1"}).status_code == 200
    assert not petition.signs.exists()
    assert flash(client.get("/petitions/petition_detail/999/"))[-1] == msg("petition_not_found")


def test_edit_petition(logged_in, petition):
    url = f"/petitions/edit_petition/{petition.id}/"
    page = logged_in.get(url)
    assert page.context["wizard"].details_form["goal"].value() == 10
    response = logged_in.post(url, petition_form(languages=("en",), title="Only English", goal="30"))
    assert flash(response)[-1] == msg("successfully_edited_petition")
    petition.refresh_from_db()
    assert (petition.title_en, petition.title_de, petition.goal) == ("Only English", None, 30)
    assert logged_in.post(url, petition_form(title="")).status_code == 200


def update_form(languages=("de", "en"), title="U", **details):
    texts = {code: {"title": title, "content": "<p>x</p>"} for code in languages}
    return wizard_data(texts, **{"is_truth": "on", **details})


def test_petition_updates(logged_in, other, petition):
    petition.signs.add(other)
    url = f"/petitions/edit_petition/{petition.id}/update/"
    assert logged_in.get(url).status_code == 200
    response = logged_in.post(url, update_form())
    assert response.url == petition.get_absolute_url()
    assert flash(response)[-1] == msg("successfully_saved_update")
    update = petition.updates.get()
    assert "Update" in Benachrichtigung.objects.get(user=other).benachrichtigung_de
    assert logged_in.post(url, update_form(is_truth=None)).status_code == 200
    assert logged_in.post(url, update_form(title="")).status_code == 200
    assert Update.objects.count() == 1

    edit_url = f"/petitions/edit_petition/{petition.id}/update/{update.id}/"
    assert logged_in.get(edit_url).context["wizard"].translation_forms["de"].initial["title"] == "U"
    logged_in.post(edit_url, update_form(languages=("de",), title="Neu"))
    update.refresh_from_db()
    assert (update.title_de, update.title_en) == ("Neu", None)
    assert Benachrichtigung.objects.filter(user=other).count() == 1  # editing does not notify again
    assert logged_in.get(f"/petitions/edit_petition/{petition.id}/update/999/").status_code == 404


def test_edit_petition_goal(logged_in, petition):
    url = f"/petitions/edit_petition/{petition.id}/"
    assert flash(logged_in.post(url, {"change_goal": "1", "goal": "50"}))[-1] == msg("successfully_updated_goal")
    petition.refresh_from_db()
    assert petition.goal == 50
    assert flash(logged_in.post(url, {"change_goal": "1", "goal": ""}))[-1] == "Dieses Feld ist zwingend erforderlich."
    response = logged_in.post(url, {"change_goal": "1", "goal": "3"})
    assert response.url == url and flash(response)[-1] == msg("goal_too_small")


def test_edit_petition_success_toggle(logged_in, other, petition):
    petition.signs.add(other)
    url = f"/petitions/edit_petition/{petition.id}/"
    assert flash(logged_in.post(url, {"success": "1"}))[-1] == msg("added_success")
    petition.refresh_from_db()
    assert petition.success
    assert flash(logged_in.post(url, {"success": "1"}))[-1] == msg("removed_success")
    assert Benachrichtigung.objects.filter(user=other).count() == 2


def test_edit_petition_permissions(logged_in, other, petition):
    petition.creator = other
    petition.save()
    response = logged_in.get(f"/petitions/edit_petition/{petition.id}/")
    assert response.url == "/petitions/petitions_overview/" and flash(response)[-1] == msg("not_authorized_to_visit")
    assert flash(logged_in.get(f"/petitions/edit_petition/{petition.id}/update/"))[-1] == msg("not_authorized_to_visit")
    assert flash(logged_in.get("/petitions/edit_petition/999/"))[-1] == msg("petition_not_found")


@pytest.mark.parametrize(
    "order, keyword, expected",
    [
        ("Titel", "", ["Alpha", "Beta"]),
        ("Titel", "bet", ["Beta"]),
        ("Ersteller", "bob", ["Beta"]),
        ("Erstellt am", "", ["Alpha", "Beta"]),
        ("Erstellt am", "1999", []),
        ("Unterschriften", "", ["Beta", "Alpha"]),
        ("Unterschriften", "1", ["Beta"]),
        (None, "", ["Alpha", "Beta"]),
    ],
)
def test_petitions_overview_post(client, user, other, petition_category, order, keyword, expected):
    Petition.objects.create(
        title_de="Alpha",
        title_en="Alpha",
        content_de="c",
        content_en="c",
        goal=10,
        creator=user,
        category=petition_category,
    )
    beta = Petition.objects.create(
        title_de="Beta",
        title_en="Beta",
        content_de="c",
        content_en="c",
        goal=10,
        creator=other,
        category=petition_category,
    )
    beta.signs.add(user)
    data = {"category": "Alle", "search_keyword": keyword}
    if order:
        data["order_by"] = order
    response = client.post("/petitions/petitions_overview/", data)
    assert [p.title_de for p in response.context["petitions"]] == expected


def test_petitions_overview_filters(logged_in, user, other, petition, petition_category, django_assert_max_num_queries):
    done = Petition.objects.create(
        title_de="Done",
        title_en="Done",
        content_de="c",
        content_en="c",
        goal=10,
        creator=other,
        category=petition_category,
        success=True,
    )
    done.signs.add(user)
    with django_assert_max_num_queries(8):
        default = logged_in.get("/petitions/petitions_overview/")
    assert [p.title_de for p in default.context["petitions"]] == ["Rettet"]
    shown = logged_in.post(
        "/petitions/petitions_overview/", {"category": "Alle", "success_visible": "on", "order_by": "Titel"}
    )
    assert [p.title_de for p in shown.context["petitions"]] == ["Done", "Rettet"]
    mine = logged_in.post(
        "/petitions/petitions_overview/", {"category": "Alle", "order_by": "von mir erstellte Petitionen"}
    )
    assert [p.title_de for p in mine.context["petitions"]] == ["Rettet"]
    signed = logged_in.post(
        "/petitions/petitions_overview/",
        {"category": "Alle", "success_visible": "on", "order_by": "von mir unterschriebene Petitionen"},
    )
    assert [p.title_de for p in signed.context["petitions"]] == ["Done"]


@pytest.mark.parametrize("order", ["von mir erstellte Petitionen", "von mir unterschriebene Petitionen"])
def test_petitions_overview_personal_filters_anonymous(client, petition, order):
    response = client.post("/petitions/petitions_overview/", {"category": "Alle", "order_by": order})
    assert response.status_code == 200 and list(response.context["petitions"]) == []


def test_petitions_overview_invalid_search(client, petition):
    response = client.post(
        "/petitions/petitions_overview/", {"category": "Alle", "order_by": "Unterschriften", "search_keyword": "x"}
    )
    assert flash(response) == [msg("signs_search_keyword_not_a_number")]


def test_petition_models(petition, other):
    petition.signs.add(other)
    assert petition.signs_count() == 1
    assert str(petition) == "Rettet"
    assert (
        str(PetitionCategory(title="c")) == "c"
        and str(Update(title="u")) == "u"
        and str(PetitionComment(comment="c")) == "c"
    )
