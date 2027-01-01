"""Adding and editing actions, distance tracking, the bonus event countdown and the statistics charts."""

import datetime
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone
from playwright.sync_api import expect

from aktionen.models import AktionenListe, BonusEvent

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def noted_type(category):
    """An action type with a note; ``action_type`` of the other fixtures has the note "a"."""
    return AktionenListe.objects.create(
        name="Zug", klimapunkte=1.5, mengeBeschreibung="Fahrten", mengeBeschreibungSingular=" Fahrt ",
        anmerkung="-", source="s", max=50, category=category,
    )  # fmt: skip


def choose(page, category, name: str) -> None:
    page.locator("#openModal").dispatch_event("click")
    page.locator(f".category-btn[data-categoryid='{category.id}']").click()
    page.locator(".item-btn", has_text=name).click()


def test_action_picker(member, category, action_type, noted_type):
    page = member.open("/de/aktionen/add/")
    modal = page.locator("#modal")
    page.locator("#openModal").dispatch_event("click")
    expect(modal).to_have_class("modal active")
    page.locator("#closeModal").dispatch_event("click")
    expect(modal).not_to_have_class("modal active")
    page.locator("#openModal").dispatch_event("click")
    page.locator("#page-categories").dispatch_event("click")  # inside: stays open
    expect(modal).to_have_class("modal active")
    modal.dispatch_event("click")
    expect(modal).not_to_have_class("modal active")

    page.locator("#openModal").dispatch_event("click")
    page.locator(f".category-btn[data-categoryid='{category.id}']").click()
    expect(page.locator("#items-title")).to_contain_text("Mobilität")
    page.locator("#items-list").dispatch_event("click")  # not on an action
    page.locator("#backToCategories").click()
    expect(page.locator("#page-categories")).to_be_visible()
    page.locator(f".category-btn[data-categoryid='{category.id}']").click()
    page.locator(".item-btn", has_text="Fahrrad").click()
    expect(page.locator("#action_type_id")).to_have_value(str(action_type.id))
    expect(page.locator("#klimapunkte_anzeige")).to_have_text("Klimapunkte pro Kilometer: 2")


def test_new_actions_are_dated_today_in_the_users_time_zone(member, user, action_type):
    # A zone whose date differs from the UTC date right now.
    zone = "Pacific/Kiritimati" if timezone.now().hour >= 10 else "Pacific/Pago_Pago"
    user.usererweitert.time_zone = zone
    user.usererweitert.save()
    page = member.open("/de/aktionen/add/")
    today = datetime.datetime.now(ZoneInfo(zone)).date().isoformat()
    expect(page.locator("#action_date")).to_have_value(today)
    expect(page.locator("#action_date")).to_have_attribute("max", today)


def test_impact_and_note(member, category, action_type, noted_type):
    page = member.open("/de/aktionen/add/")
    quantity = page.locator("#action_quantity")
    impact = page.locator("#impact_anzeige")
    quantity.fill("2")  # no action chosen yet
    expect(impact).to_have_text("")
    choose(page, category, "Fahrrad")
    expect(impact).to_contain_text("4")
    for invalid in ["0", "abc", ""]:
        quantity.fill(invalid)
        expect(impact).to_have_text("")
    quantity.fill("2,5")
    expect(impact).to_contain_text("5")

    note = page.locator("#anmerkung-box")
    page.click("#anmerkung-button")
    expect(note).to_be_visible()
    page.click("#anmerkung-button")
    expect(note).to_be_hidden()
    choose(page, category, "Zug")
    expect(page.locator("#anmerkung-button")).to_be_hidden()
    expect(note).to_have_text("")


def test_editing_an_action(member, user, category, action_type, noted_type, make_aktion):
    aktion = make_aktion(user, action_type, 3)
    page = member.open(f"/de/users/action_detail/{aktion.id}/{user.id}/")
    impact = page.locator("#impact_anzeige")
    expect(impact).to_contain_text("6")  # filled when the page loads
    page.locator(".accordion-header").first.click()

    quantity = page.locator("#action_quantity")
    for invalid in ["0", "abc"]:
        quantity.fill(invalid)
        expect(impact).to_have_text("")
    quantity.fill("4")
    expect(impact).to_contain_text("8")

    modal = page.locator("#modal")
    page.locator("#openModal").dispatch_event("click")
    page.locator("#closeModal").dispatch_event("click")
    expect(modal).not_to_have_class("modal active")
    page.locator("#openModal").dispatch_event("click")
    page.locator("#page-categories").dispatch_event("click")
    modal.dispatch_event("click")
    expect(modal).not_to_have_class("modal active")

    page.locator("#openModal").dispatch_event("click")
    page.locator(f".category-btn[data-categoryid='{category.id}']").click()
    page.locator("#items-list").dispatch_event("click")
    page.locator("#backToCategories").click()
    page.locator(f".category-btn[data-categoryid='{category.id}']").click()
    page.locator(".item-btn", has_text="Zug").click()
    expect(page.locator("#anmerkung-button")).to_be_hidden()
    choose(page, category, "Fahrrad")
    page.click("#anmerkung-button")
    expect(page.locator("#anmerkung-box")).to_be_visible()
    page.click("#anmerkung-button")
    expect(page.locator("#anmerkung-box")).to_be_hidden()


@pytest.mark.parametrize("path", ["add", "detail"])
def test_impact_that_cannot_be_computed(member, user, action_type, make_aktion, path):
    aktion = make_aktion(user, action_type, 3)
    url = "/de/aktionen/add/" if path == "add" else f"/de/users/action_detail/{aktion.id}/{user.id}/"
    page = member.open(url)
    page.evaluate("document.getElementById('action_type').dataset.klimapunkte = 'x'")
    page.locator("#action_quantity").fill("2")
    expect(page.locator("#impact_anzeige")).to_have_text("")


# ---- distance tracking -----------------------------------------------------------------------------

GEOLOCATION = """
window.watches = [];
window.cleared = [];
Object.defineProperty(navigator, 'geolocation', {value: {
    watchPosition(success, error) { window.watches.push({success, error}); return window.watches.length; },
    clearWatch(id) { window.cleared.push(id); },
}});
window.moveTo = (latitude) => window.watches.at(-1).success({coords: {latitude, longitude: 9}});
"""


@pytest.fixture
def distance_type(action_type):
    action_type.track_kilometerly = True
    action_type.save()
    return action_type


def tracking_page(member, path: str = "/de/aktionen/track/"):
    page = member.prepare()
    page.add_init_script(GEOLOCATION)
    return member.open(path, page)


def start(page, action_type) -> None:
    page.locator(f"[id='{action_type.id}']").dispatch_event("click")


def stop(page) -> None:
    page.locator("#distance-tracking-button").dispatch_event("click")


def posted_distances(page, answer: dict | None) -> list:
    """Answer the tracking requests with ``answer`` (None: no connection) and record them."""
    sent = []

    def handle(route):
        if route.request.method != "POST":
            return route.fallback()
        sent.append(route.request.post_data)
        return route.abort() if answer is None else route.fulfill(json=answer)

    page.route("**/aktionen/track/", handle)
    return sent


def test_tracking_a_distance(member, distance_type):
    page = tracking_page(member)
    sent = posted_distances(page, {"success": True, "action_id": 7, "user_id": 8})
    start(page, distance_type)
    info = page.locator("#distance-tracking-info")
    expect(info).to_contain_text("0 Meter")
    page.evaluate("moveTo(48); moveTo(48); moveTo(48.001)")  # standing still is ignored
    expect(info).to_contain_text("111 Meter")
    page.evaluate("window.watches[0].error(new Error('no signal'))")
    stop(page)
    expect(page.locator("#js-tracking-msg a")).to_have_attribute("href", "/users/action_detail/7/8")
    assert page.evaluate("window.cleared") == [1]
    assert len(sent) == 1 and '"distance"\r\n\r\n111' in sent[0]


def test_tracking_twice_records_every_distance_once(member, distance_type):
    page = tracking_page(member)
    sent = posted_distances(page, {"success": True, "action_id": 7, "user_id": 8})
    for latitude in (48.001, 48.002):
        start(page, distance_type)
        page.evaluate(f"moveTo(48); moveTo({latitude})")
        stop(page)
    page.wait_for_timeout(200)
    assert len(sent) == 2
    assert page.evaluate("window.cleared") == [1, 2]


def test_tracking_without_moving(member, distance_type):
    page = tracking_page(member)
    sent = posted_distances(page, {})
    start(page, distance_type)
    stop(page)
    expect(page.locator("#js-tracking-msg")).to_have_class("error-message")
    assert sent == []


@pytest.mark.parametrize(
    "answer, text", [({"success": False, "error": "kaputt"}, "kaputt"), (None, "Fehler beim Eintragen der Aktion.")]
)
def test_tracking_fails(member, distance_type, answer, text):
    page = tracking_page(member)
    posted_distances(page, answer)
    start(page, distance_type)
    page.evaluate("moveTo(48); moveTo(48.01)")
    stop(page)
    expect(page.locator("#js-tracking-msg")).to_contain_text(text)


def test_tracking_starts_from_the_address(member, distance_type):
    page = tracking_page(member, f"/de/aktionen/track/?autostart-distance-id={distance_type.id}")
    expect(page.locator("#distance-tracking-button")).to_be_visible()
    assert page.evaluate("location.search") == ""


# ---- bonus event countdown -------------------------------------------------------------------------


def countdown_page(member, seconds: int, **options):
    now = timezone.now().replace(microsecond=0)
    BonusEvent.objects.create(
        name="Aktion", start=now - datetime.timedelta(days=1), end=now + datetime.timedelta(days=2)
    )
    page = member.prepare()
    page.clock.install(time=now)
    member.open("/de/aktionen/add/", page)
    page.evaluate("() => {}")
    return page


def values(page) -> list[str]:
    return page.locator("#bonus-event-countdown .flip-card").evaluate_all("cards => cards.map((c) => c.dataset.value)")


def test_countdown_flips_and_hides(member, action_type):
    page = countdown_page(member, 0)
    before = values(page)
    page.clock.run_for(1000)
    assert values(page) != before
    card = page.locator("#bonus-event-countdown .flip-card").last
    card.evaluate(
        "card => { card.querySelector('.flip-fold').dispatchEvent(new AnimationEvent('animationend', {bubbles: true}));"
        "card.querySelector('.flip-unfold').dispatchEvent(new AnimationEvent('animationend', {bubbles: true})); }"
    )
    expect(card).not_to_have_class("flip-card flipping")
    page.clock.fast_forward("49:00:00")
    page.clock.run_for(2000)
    assert values(page) == ["00", "00", "00", "00"]
    expect(page.locator(".bonus-event-banner")).to_be_hidden()


def test_countdown_without_motion(make_site, user, action_type):
    site = make_site(reduced_motion="reduce")
    site.consent()
    site.login(user)
    page = countdown_page(site, 0)
    page.clock.run_for(1000)
    expect(page.locator("#bonus-event-countdown .flipping")).to_have_count(0)


# ---- statistics ------------------------------------------------------------------------------------


@pytest.mark.parametrize("scheme, color", [("light", "#666"), ("dark", "#b6bdc6")])
def test_statistics_chart(make_site, user, action_type, make_aktion, scheme, color):
    make_aktion(user, action_type, 3)
    site = make_site(color_scheme=scheme)
    site.consent()
    site.login(user)
    page = site.open("/de/personals/statistics/")
    expect(page.locator("#cards .metric-value").first).to_have_text("6")
    expect(page.locator(".metric-pct").first).to_have_text("100%")
    assert page.evaluate("Chart.defaults.color") == color
    labels = page.evaluate(
        "() => { const chart = Chart.getChart('klimaChart');"
        "const {callbacks} = chart.options.plugins.tooltip;"
        "const item = {parsed: {y: 6}, dataset: {label: 'Mobilität'}};"
        "return [callbacks.label(item), callbacks.footer([item, item])]; }"
    )
    assert "Mobilität" in labels[0] and "12" in labels[1]

    page.locator("#period-btns").dispatch_event("click")  # beside the buttons
    page.locator(".period-btn[data-period='7']").click()
    site.wait_for_navigation("/de/personals/statistics/?days=7")


def test_statistics_with_many_days(member, user, action_type, make_aktion):
    for days in range(12):
        make_aktion(user, action_type, 1, date=timezone.localdate() - datetime.timedelta(days=days))
    page = member.open("/de/personals/statistics/")
    assert page.evaluate("Chart.getChart('klimaChart').data.datasets[0].pointRadius") == 0
