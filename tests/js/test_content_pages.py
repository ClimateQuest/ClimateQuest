"""Events, petitions, articles and the forum: overviews, long comments and the fake news notice."""

import datetime

import pytest
from django.utils import timezone
from playwright.sync_api import expect

from artikel.models import Answer as ArtikelAnswer
from artikel.models import Artikel
from artikel.models import Category as ArtikelCategory
from artikel.models import Comment as ArtikelComment
from events.models import Event, Question
from petitions.models import Category as PetitionCategory
from petitions.models import Comment as PetitionComment
from petitions.models import Petition

pytestmark = pytest.mark.django_db(transaction=True)

LONG = "lang " * 40


@pytest.mark.parametrize(
    "path, hiding",
    [
        ("/de/events/overview/", ["von mir erstellte Events", "Events, bei denen ich Teilnehmer bin"]),
        ("/de/petitions/petitions_overview/", ["von mir erstellte Petitionen", "von mir unterschriebene Petitionen"]),
        ("/de/artikel/artikel_overview/", ["von mir erstellte Artikel", "von mir gelikte Artikel"]),
        ("/de/forum/forum_overview/", []),
    ],
)
def test_search_is_hidden_for_own_entries(member, path, hiding):
    page = member.open(path)
    order = page.locator("select[name=order_by]")
    values = order.locator("option").evaluate_all("options => options.map((option) => option.value)")
    hiding = hiding or [value for value in values if value.startswith("von mir")]
    assert len(hiding) == 2
    search = page.locator("#search_keyword_div")
    for value in hiding:
        order.select_option(value)
        expect(search).to_be_hidden()
        order.select_option(values[0])
        expect(search).to_be_visible()


@pytest.mark.parametrize(
    "days, label",
    [
        (-1, "vergangen"),
        (0, "heute"),
        (1, "morgen"),
        (2, "übermorgen"),
        (7, "innerhalb der nächsten Woche"),
        (30, "innerhalb der nächsten 30 Tage"),
        (365, "innerhalb des nächsten Jahres"),
        (366, "noch über ein Jahr entfernt"),
    ],
)
def test_events_show_how_far_away_they_are(member, user, days, label):
    noon = datetime.datetime(2030, 3, 10, 12, tzinfo=datetime.UTC)
    Event.objects.create(
        name="E", description="d", adress="x", date_time=noon + datetime.timedelta(days=days), duration=1, creator=user
    )
    page = member.prepare()
    page.clock.install(time=noon)
    member.open("/de/events/overview/", page)
    expect(page.locator(".event-date-relative")).to_have_text(label)


@pytest.fixture
def commented(user, other):
    """Pages with one long and one short comment, by path."""
    event = Event.objects.create(
        name="E", description="d", adress="x", date_time=timezone.now(), duration=1, creator=other
    )
    petition = Petition.objects.create(
        title="P", content="c", goal=5, creator=other, category=PetitionCategory.objects.create(title="K")
    )
    article = Artikel.objects.create(
        name="A", content="c", creator=other, category=ArtikelCategory.objects.create(title="K")
    )
    for text in [LONG, "kurz"]:
        event.questions.add(Question.objects.create(question=text, user=other))
        petition.comments.add(PetitionComment.objects.create(comment=text, user=other))
        comment = ArtikelComment.objects.create(comment=text, user=other)
        comment.answers.add(ArtikelAnswer.objects.create(answer="ok", user=user))
        article.comments.add(comment)
    return {
        "event": f"/de/events/detail/{event.id}/",
        "petition": f"/de/petitions/petition_detail/{petition.id}",
        "article": f"/de/artikel/artikel_detail/{article.id}",
    }


@pytest.mark.parametrize("kind", ["event", "petition", "article"])
def test_long_comments_can_be_expanded(member, commented, kind):
    path = commented[kind]
    page = member.open(path)
    buttons = page.locator(".comment .toggle-button")
    visible = buttons.locator("visible=true")
    expect(visible).to_have_count(1)
    wrapper = page.locator(".comment:has(.toggle-button:visible) .text-wrapper")
    visible.click()
    expect(wrapper).to_have_class("text-wrapper expanded")
    expect(visible).to_have_text("Weniger anzeigen")
    visible.click()
    expect(wrapper).to_have_class("text-wrapper")
    expect(visible).to_have_text("Mehr anzeigen")


def test_fake_news_notice_can_be_closed(member, user):
    article = Artikel.objects.create(
        name="A", content="c", creator=user, blocked=True, category=ArtikelCategory.objects.create(title="K")
    )
    page = member.open(f"/de/artikel/artikel_detail/{article.id}")
    overlay = page.locator("#fake-news-overlay")
    page.locator(".fn-popup").dispatch_event("click")
    expect(overlay).to_be_visible()
    overlay.dispatch_event("click")
    expect(overlay).to_be_hidden()
    overlay.evaluate("element => { element.style.display = ''; }")
    page.locator(".fn-close").dispatch_event("click")
    expect(overlay).to_be_hidden()
    overlay.evaluate("element => { element.remove(); document.dispatchEvent(new Event('DOMContentLoaded')); }")


def test_successful_petition_celebrates(member, user):
    petition = Petition.objects.create(
        title="P", content="c", goal=5, creator=user, success=True, category=PetitionCategory.objects.create(title="K")
    )
    page = member.open(f"/de/petitions/petition_detail/{petition.id}")
    expect(page.locator("#confetti-canvas")).to_have_count(1)
