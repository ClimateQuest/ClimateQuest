"""Start page, facts and the other single pages."""

import pytest
from playwright.sync_api import expect

from hall_of_fame.models import HallOfFameEntry
from home.models import Benachrichtigung
from tests.js.browser import wait_until
from tests.js.fakes import STANDALONE

pytestmark = pytest.mark.django_db(transaction=True)


# ---- the scrolling stories: start page and facts ---------------------------------------------------

STORIES = ["/de/", "/de/pages/facts/"]


def story(site, path: str, init: str = ""):
    page = site.prepare()
    page.add_init_script(init)
    return site.open(path, page)


@pytest.mark.parametrize("path", STORIES)
def test_story_chapters(site, path):
    page = story(site, path)
    panels = page.locator("#hq-stage .hq-panel")
    dots = page.locator("#hq-dots button")
    expect(dots).to_have_count(panels.count())
    expect(dots.first).to_have_attribute("aria-current", "true")
    dots.nth(2).dispatch_event("click")
    expect(dots.nth(2)).to_have_attribute("aria-current", "true")
    page.locator("#hq-stage [data-next]").nth(2).dispatch_event("click")
    expect(dots.nth(3)).to_have_attribute("aria-current", "true")
    expect(page.locator("#hq-progress")).not_to_have_attribute("style", "transform: scaleX(0);")
    expect(page.locator("#hq-ticker")).to_contain_text(" t")
    expect(page.locator("#hq-ticker")).not_to_have_text("0 t")


@pytest.mark.parametrize("path", STORIES)
def test_story_progress_without_anything_to_scroll(site, path):
    page = story(site, path)
    page.evaluate(
        "() => { const stage = document.getElementById('hq-stage');"
        " [...stage.children].forEach((child) => { child.style.display = 'none'; });"
        " stage.dispatchEvent(new Event('scroll')); }"
    )
    expect(page.locator("#hq-progress")).to_have_attribute("style", "transform: scaleX(0);")


@pytest.mark.parametrize("path", STORIES)
def test_story_counts_up(site, path):
    page = story(site, path)
    number = page.locator("[data-count='37']").first
    number.evaluate("element => element.closest('.hq-panel').scrollIntoView()")
    page.wait_for_timeout(1500)  # past the last animation frame (rounding shows the final value earlier)
    expect(number).to_have_text("37")


@pytest.mark.parametrize("path", STORIES)
def test_story_without_motion(make_site, path):
    site = make_site(reduced_motion="reduce")
    site.consent()
    page = story(site, path)
    page.locator("#hq-dots button").nth(1).dispatch_event("click")
    page.locator("#hq-stage [data-next]").nth(2).dispatch_event("click")
    expect(page.locator("#hq-dots button").nth(3)).to_have_attribute("aria-current", "true")
    number = page.locator("[data-count]").first
    number.evaluate("element => element.closest('.hq-panel').scrollIntoView()")
    expect(number).to_have_attribute("data-done", "1")  # entered, so the count-up was skipped
    assert page.evaluate("[...document.querySelectorAll('.hq-panel')].every((p) => !p.style.getPropertyValue('--p'))")


@pytest.mark.parametrize("path", STORIES)
def test_story_skips_broken_numbers_and_survives_without_focus(site, path):
    page = story(
        site,
        path,
        "HTMLElement.prototype.focus = () => { throw new Error('no focus'); };"
        "document.addEventListener('readystatechange', () => {});"
        "const observe = IntersectionObserver.prototype.observe;"
        "IntersectionObserver.prototype.observe = function (panel) {"
        "  panel.querySelectorAll('[data-count]').forEach((el) => { el.dataset.count = 'x'; });"
        "  observe.call(this, panel);"
        "};",
    )
    number = page.locator("[data-count]").first
    number.evaluate("element => element.closest('.hq-panel').scrollIntoView()")
    expect(number).to_have_attribute("data-done", "1")


@pytest.mark.parametrize("init, offered", [("", True), (STANDALONE, False)])
def test_start_page_offers_the_app_in_a_browser_only(site, init, offered):
    page = story(site, "/de/", init)
    link = page.locator("#hq-app-link")
    expect(link).to_have_count(1)
    assert link.evaluate("element => element.hidden") is not offered


# ---- sustainability report and companies -----------------------------------------------------------


def test_sustainability_sections_fade_in(site):
    page = site.open("/de/pages/aknachhaltigkeit/")
    expect(page.locator("section.visible").first).to_be_attached()
    page.evaluate("document.body.insertAdjacentHTML('beforeend', '<a id=\"jump\" href=\"#header\">up</a>');")
    anchor = page.locator("a[href^='#']:not(#jump):not([href='#'])")
    target = anchor.first if anchor.count() else None
    if target:
        target.dispatch_event("click")
        assert page.evaluate("location.hash") == ""


def open_animations(site):
    """The companies page with every accordion open; returns the animations."""
    page = site.open("/de/companies-schools")
    expect(page.locator("script[src*=lottie]")).to_have_count(0)  # nothing is visible yet
    for header in page.locator(".accordion-header").all():
        header.click()
    return page, page.locator(".lottie-anim")


def scroll_until_loaded(page, animation, attempts: int = 50):
    """Scroll again while loading: animations rendering above (their placeholders have no height) move it away."""
    for _attempt in range(attempts):
        animation.scroll_into_view_if_needed()
        if animation.get_attribute("role") == "button":
            break
        page.wait_for_timeout(100)
    expect(animation).to_have_attribute("role", "button")


@pytest.mark.parametrize("start_view", ["true", "false"])
def test_companies_animation_plays_on_request(site, start_view):
    page, animations = open_animations(site)
    animation = page.locator(".lottie-anim").first
    animation.evaluate("(element, value) => { element.dataset.startview = value; }", start_view)
    animation.scroll_into_view_if_needed()
    expect(animation).to_have_attribute("role", "button")
    expect(animation.locator("svg")).to_have_count(1)
    page.wait_for_timeout(500)  # the animation data is fetched
    animation.press("a")
    expect(animation).not_to_have_attribute("data-playing", "true")
    for start in [
        lambda: animation.dispatch_event("click"),
        lambda: animation.press("Enter"),
        lambda: animation.press(" "),
    ]:
        start()
        start()  # already playing
        expect(animation).to_have_attribute("data-playing", "false", timeout=20_000)


def test_companies_animations_load_one_library(site):
    page, animations = open_animations(site)
    for animation in animations.all():
        scroll_until_loaded(page, animation)
    expect(page.locator("script[src*=lottie]")).to_have_count(1)


def test_companies_animation_library_is_retried(site):
    attempts = []
    site.context.route("**/lottie.min.js", lambda route: (attempts.append(1), route.abort()))
    page, animations = open_animations(site)
    animation = animations.first
    animation.scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(300)
    animation.scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    assert len(attempts) >= 2
    expect(animation).not_to_have_attribute("role", "button")


# ---- dashboard -------------------------------------------------------------------------------------


@pytest.fixture
def dashboard(member):
    def _open(init: str = "", path: str = "/de/dashboard/"):
        page = member.prepare()
        page.add_init_script(init)
        return member.open(path, page)

    return _open


def permission(state: str) -> str:
    return (
        f"window.Notification = {{permission: '{state}', requested: 0,"
        " requestPermission() { this.requested += 1; }};"
    )


def test_dashboard_asks_for_notifications(dashboard):
    page = dashboard(permission("default"))
    page.locator("#reqBtnMsg").click()
    assert page.evaluate("Notification.requested") == 1
    expect(page.locator("#request_permission_notification")).to_be_hidden()


@pytest.mark.parametrize("init", [permission("granted"), permission("denied"), "delete window.Notification;"])
def test_dashboard_without_a_permission_to_ask_for(dashboard, init):
    page = dashboard(init)
    expect(page.locator("#request_permission_notification")).to_be_empty()


def test_dashboard_shares_the_invite_link(dashboard, member):
    member.flash("Angemeldet")
    page = dashboard(path="/de/dashboard/#_=_")
    wait_until(page, "location.hash === ''")
    page.click("#copy-invite-link")
    expect(page.locator("#share-url-display")).to_contain_text("ref=")


# ---- notifications, admin, rankings ----------------------------------------------------------------


def test_opened_notification_is_highlighted(member, user):
    note = Benachrichtigung.objects.create(user=user, benachrichtigung="Hallo")
    page = member.open(f"/de/benachrichtigungen/{note.id}/")
    expect(page.locator("#focus.flash")).to_have_count(1)


def test_notifications_without_a_highlight(member):
    member.open("/de/benachrichtigungen/")


@pytest.mark.parametrize(
    "receiver, hint",
    [
        ("user", "Anmeldename"),
        ("family-members", "Family-Name"),
        ("community-members", "Community-Name"),
        ("event-participants", "Event-Id"),
    ],
)
def test_admin_form_explains_the_name_field(site, staff, receiver, hint):
    site.login(staff)
    page = site.open("/de/admin/")
    page.locator("#receiver").evaluate(
        "(select, value) => { select.add(new Option(value, value)); select.value = value;"
        " select.dispatchEvent(new Event('change')); }",
        receiver,
    )
    expect(page.locator("#name")).to_have_attribute("placeholder", hint)


def test_admin_form_with_another_receiver(site, staff):
    site.login(staff)
    page = site.open("/de/admin/")
    before = page.locator("#name").get_attribute("placeholder")
    page.locator("#receiver").evaluate(
        "select => { select.add(new Option('x', 'x')); select.value = 'x'; select.dispatchEvent(new Event('change')); }"
    )
    assert page.locator("#name").get_attribute("placeholder") == before


def test_hall_of_fame_jumps_to_me(member, user):
    HallOfFameEntry.objects.create(user=user, description="d")
    page = member.open("/de/hall_of_fame/hall_of_fame/")
    page.locator("#me").evaluate("me => { me.scrollIntoView = () => { window.scrolled = true; }; }")
    page.locator("#to-me").dispatch_event("click")
    assert page.evaluate("window.scrolled")


def test_waiting_for_a_late_condition_respects_the_content_security_policy(site):
    page = site.open("/de/pages/facts/")
    page.evaluate("setTimeout(() => { window.late = true; }, 300)")
    wait_until(page, "window.late === true")
    with pytest.raises(AssertionError, match="never became true"):
        wait_until(page, "window.never === true", timeout_ms=100)
