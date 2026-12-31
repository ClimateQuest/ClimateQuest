"""The scripts of templates/base.html: navigation, sharing, forms, editor, accordion and app messages."""

import pytest
from playwright.sync_api import expect

from aktionen.models import TrackedActions
from tests.js.fakes import FAILING_IOS_HANDLERS, IOS_HANDLERS, STANDALONE

pytestmark = pytest.mark.django_db(transaction=True)

MOBILE = {"viewport": {"width": 500, "height": 800}}
ANDROID = "Mozilla/5.0 (Linux; Android 16) AppleWebKit/537.36 Chrome/140 Mobile Safari/537.36"


@pytest.fixture
def page(member):
    return member.open("/de/support/")


def console_of(page) -> list[str]:
    lines = []
    page.on("console", lambda message: lines.append(message.text))
    return lines


# ---- loading spinner, app detection, store badges ---------------------------------------------------


def test_loading_spinner(page):
    spinner = page.locator("#loading")
    expect(spinner).to_be_hidden()
    page.evaluate("showLoading()")
    expect(spinner).to_be_visible()
    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: false}))")
    expect(spinner).to_be_visible()
    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")
    expect(spinner).to_be_hidden()
    page.evaluate("window.dispatchEvent(new Event('visibilitychange'))")
    assert page.evaluate("isStandalone") is False


REVIEW_HANDLER_ONLY = "window.webkit = {messageHandlers: {'request-review': {postMessage() {}}}};"


@pytest.mark.parametrize(
    "init, hidden", [("", False), (STANDALONE, True), (IOS_HANDLERS, True), (REVIEW_HANDLER_ONLY, True)]
)
def test_store_badges_only_in_a_normal_browser(member, init, hidden):
    page = member.prepare()
    page.add_init_script(init)
    member.open("/de/pages/mobile-apps/", page)
    expect(page.locator(".store-badges")).not_to_have_count(0)
    assert page.evaluate("[...document.querySelectorAll('.store-badges')].every((badges) => badges.hidden)") is hidden


# ---- hover styles on touch devices -----------------------------------------------------------------

STYLES = """
const style = document.createElement('style');
style.nonce = document.querySelector('style[nonce]')?.nonce;
document.head.appendChild(style);
const sheet = new CSSStyleSheet();
sheet.replaceSync('a:hover {color: red} b {color: red} @media screen { i:hover {color: red} u {color: red} }');
const crossOrigin = {get cssRules() { throw new DOMException('SecurityError'); }};
Object.defineProperty(document, 'styleSheets', {value: [crossOrigin, {cssRules: null}, sheet]});
removeHoverStyles();
[...sheet.cssRules].flatMap((rule) => rule.cssRules?.length ? [...rule.cssRules] : [rule])
    .map((rule) => rule.selectorText);
"""


@pytest.mark.parametrize("touch, expected", [(True, ["b", "u"]), (False, ["a:hover", "b", "i:hover", "u"])])
def test_hover_styles_are_removed_on_touch_devices(make_site, user, touch, expected):
    site = make_site(has_touch=touch, is_mobile=touch)
    site.consent()
    site.login(user)
    page = site.open("/de/support/")
    session = page.context.new_cdp_session(page)
    result = session.send("Runtime.evaluate", {"expression": f"{{{STYLES}}}", "returnByValue": True})
    assert result["result"]["value"] == expected


# ---- navigation ------------------------------------------------------------------------------------


def test_mobile_navigation_overlays(make_site, user):
    site = make_site(**MOBILE)
    site.consent()
    site.login(user)
    page = site.open("/de/support/")
    trigger = page.locator(".mobile-menu-trigger").first
    overlay = page.locator(f".mobile-menu-overlay[data-menu='{trigger.get_attribute('data-menu')}']")
    trigger.click()
    expect(overlay).to_have_class("mobile-menu-overlay active")
    overlay.locator("a").first.dispatch_event("click")  # a click inside keeps it open
    expect(overlay).to_have_class("mobile-menu-overlay active")
    overlay.dispatch_event("click")  # the backdrop closes it
    expect(overlay).to_have_class("mobile-menu-overlay")
    trigger.dispatch_event("click")
    overlay.locator(".mobile-menu-close").first.dispatch_event("click")
    expect(overlay).to_have_class("mobile-menu-overlay")

    # Triggers and close buttons without an overlay do nothing.
    page.evaluate(
        "document.getElementById('header').insertAdjacentHTML('beforeend', "
        "'<a class=\"mobile-menu-trigger\" data-menu=\"none\">n</a><a class=\"mobile-menu-close\">c</a>');"
        "renderMobileNav();"
    )
    page.locator(".mobile-menu-trigger[data-menu=none]").dispatch_event("click")
    page.locator("#header > .mobile-menu-close").dispatch_event("click")
    expect(page.locator(".mobile-menu-overlay.active")).to_have_count(0)


@pytest.mark.parametrize("role", ["anonymous", "user", "staff"])
def test_desktop_navigation(site, user, staff, role):
    from home.models import Benachrichtigung

    person = {"anonymous": None, "user": user, "staff": staff}[role]
    if person:
        Benachrichtigung.objects.create(user=person, benachrichtigung="Hallo")
        site.login(person)
    page = site.open("/de/support/")
    nav = page.locator("#header nav").first
    expect(nav.locator("a[href$='/personals/login/']")).to_have_count(0 if person else 1)
    expect(nav.locator("a[href$='/ClimateQuestAdmin/']")).to_have_count(1 if role == "staff" else 0)
    expect(page.locator("#benachrichtigungen-count")).to_have_count(1 if person else 0)

    toggle = page.locator(".dropdown .nav-link").first
    content = page.locator(".dropdown-content").first
    toggle.click()
    expect(content).to_have_class("dropdown-content visible")
    content.dispatch_event("click")
    expect(content).to_have_class("dropdown-content visible")
    page.locator("body").dispatch_event("click")
    expect(content).to_have_class("dropdown-content")


def test_navigation_follows_the_window_size(page):
    expect(page.locator("#header .dropdown").first).to_be_attached()
    page.set_viewport_size({"width": 600, "height": 800})
    expect(page.locator("#header .dropdown")).to_have_count(0)
    page.set_viewport_size({"width": 1400, "height": 800})
    expect(page.locator("#header .dropdown").first).to_be_attached()


def test_up_button(page):
    button = page.locator("#up-btn")
    page.evaluate("document.body.style.minHeight = '5000px'; window.scrollTo(0, 500)")
    expect(button).to_be_visible()
    button.click()
    expect(button).to_be_hidden()


# ---- sharing ---------------------------------------------------------------------------------------


def test_share_overlay(page):
    overlay = page.locator("#shareOverlay")
    page.locator(".openShareOverlay").first.click()
    expect(overlay).to_be_visible()
    overlay.locator(".overlay-content").dispatch_event("click")
    expect(overlay).to_be_visible()
    overlay.dispatch_event("click")
    expect(overlay).to_be_hidden()
    page.evaluate("openOverlay()")
    page.locator("#shareOverlay .closeShareOverlay").click()
    expect(overlay).to_be_hidden()


def test_share_another_link(page):
    page.evaluate("shareDifferentLink('https://example.org/x')")
    expect(page.locator("#shareOverlay")).to_be_visible()
    expect(page.locator("#share-url-display")).to_have_text("https://example.org/x")
    hrefs = page.evaluate("[...document.querySelectorAll('[data-share-platform]')].map((link) => link.href)")
    assert len(hrefs) == 5 and all("example.org/x" in href for href in hrefs)
    dialogs = []
    page.on("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    page.evaluate("() => { navigator.share = undefined; navigator.clipboard.writeText = async () => {}; }")
    page.click("#share")
    page.click("#copy_button")
    page.click("#generateQrCode")
    expect(page.locator("#qrcodeDownload")).to_be_visible()
    assert len(dialogs) == 1
    page.evaluate("document.getElementById('share-url-display').remove(); updateShareUrl('https://example.org/y')")


def test_native_share(page):
    logs = console_of(page)
    page.evaluate("() => { window.shared = []; navigator.share = async (data) => window.shared.push(data.url); }")
    page.evaluate("openOverlay()")
    page.click("#share")
    assert page.evaluate("window.shared") == [page.url]
    page.evaluate("() => { navigator.share = async () => { throw new Error('cancelled'); }; }")
    page.click("#share")
    page.wait_for_timeout(100)
    assert any("cancelled" in line for line in logs)


def test_share_is_not_supported(page):
    dialogs = []
    page.on("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    page.evaluate("navigator.share = undefined; openOverlay()")
    page.click("#share")
    assert dialogs == ["Teilen wird auf diesem Gerät nicht unterstützt."]


@pytest.mark.parametrize(
    "write, label", [("async () => {}", "Link kopiert"), ("async () => { throw 1 }", "Kopieren fehlgeschlagen")]
)
def test_copy_link(member, write, label):
    page = member.prepare()
    page.clock.install()
    member.open("/de/support/", page)
    page.evaluate(f"navigator.clipboard.writeText = {write}; openOverlay()")
    button = page.locator("#copy_button")
    button.click()
    expect(button).to_have_text(label)
    page.clock.run_for(1100)
    expect(button).to_have_text("Link kopieren")


def test_qr_code(page):
    page.evaluate("openOverlay()")
    page.click("#generateQrCode")
    expect(page.locator("#qrcodeDownload")).to_be_visible()
    with page.expect_download() as download:
        page.click("#qrcodeDownload")
    assert download.value.suggested_filename == "qrcode.png"
    page.click("#generateQrCode")  # the library is already there
    expect(page.locator("#qrcodeDownload")).to_have_count(1)


def test_qr_code_library_cannot_be_loaded(page):
    attempts = []
    page.route("**/qrcode.min.js", lambda route: (attempts.append(1), route.abort()))
    page.evaluate("openOverlay(); generateQrCode('x'); generateQrCode('x')")  # one shared download
    page.wait_for_timeout(300)
    page.evaluate("generateQrCode('x')")  # tried again after the failure
    page.wait_for_timeout(300)
    assert len(attempts) == 2
    expect(page.locator("#qrcodeDownload")).to_have_count(0)


# ---- forms -----------------------------------------------------------------------------------------

FORMS = """
document.body.insertAdjacentHTML('beforeend',
    '<form class="form-confirm" id="default" action="#a"><button>a</button></form>' +
    '<form class="form-confirm" id="own" data-confirm="Sicher?" action="#b"><button>b</button></form>');
"""


def test_forms_and_links_show_the_spinner(member):
    page = member.open("/de/users/overview/")
    page.locator("input[name=search_keyword]").fill("a")
    page.locator("input[name=search_keyword]").press("Enter")
    member.wait_for_navigation("/de/users/overview/")
    expect(page.locator("#loading")).to_be_visible()
    page.evaluate("hideLoading()")
    page.locator("footer a[href$='/impressum/']").first.click()
    member.wait_for_navigation("/impressum/")
    expect(page.locator("#loading")).to_be_visible()


@pytest.mark.parametrize("accept", [True, False])
def test_forms_that_ask_for_confirmation(member, user, action_type, accept):
    action_type.track_weekly = True
    action_type.save()
    TrackedActions.objects.create(action=action_type, user=user)
    page = member.open("/de/aktionen/track/")
    asked = []
    page.on("dialog", lambda dialog: (asked.append(dialog.message), dialog.accept() if accept else dialog.dismiss()))
    forms = page.locator("form.form-confirm")
    expect(forms).not_to_have_count(0)
    page.evaluate("const form = document.querySelector('form.form-confirm'); form.requestSubmit()")
    page.wait_for_timeout(200)
    assert len(asked) == 1
    assert bool(member.navigations) is accept


def test_confirmation_without_own_text(member, user):
    from artikel.models import Artikel
    from artikel.models import Category as ArtikelCategory

    article = Artikel.objects.create(
        name="A", content="c", creator=user, category=ArtikelCategory.objects.create(title="K")
    )
    page = member.open(f"/de/artikel/edit_artikel/{article.id}")
    asked = []
    page.on("dialog", lambda dialog: (asked.append(dialog.message), dialog.dismiss()))
    page.evaluate(
        "const form = document.querySelector('form.form-confirm');"
        "delete form.dataset.confirm; form.requestSubmit()"
    )
    assert asked == ["Bist du sicher?"]


# ---- rich text editor ------------------------------------------------------------------------------


@pytest.fixture
def forum_post(user):
    from forum.models import Category, ForumPost

    category = Category.objects.create(title="Fragen")
    return ForumPost.objects.create(title="Frage", content="<p>q</p>", creator=user, category=category)


def test_disallowed_html_is_listed(page):
    found = page.evaluate(
        "findDisallowedHtml('<style>a{}</style><p class=\"x\">a<img src=\"y\"></p><a href=\"/\">l</a>')"
    )
    assert found == ["p[class]", "<img>", "<style>"]


def test_html_view_of_the_editor(member, forum_post):
    page = member.open(f"/de{forum_post.get_absolute_url()}")
    editor = page.locator(".ql-editor")
    editor.wait_for()
    editor.fill("Antwort")
    toggle = page.locator("button[aria-label^=HTML]")
    source = page.locator("textarea.quill-html-source")
    warning = page.locator(".quill-html-warning")
    toggle.click()
    expect(source).to_have_value("<p>Antwort</p>")
    expect(warning).to_be_hidden()
    source.fill("<div>x</div>")
    expect(warning).to_contain_text("<div>")
    source.fill("<p>neu</p>")
    expect(warning).to_be_hidden()
    toggle.click()
    expect(editor).to_have_text("neu")
    expect(source).to_be_hidden()

    page.locator("input[name=is_truth]").dispatch_event("click")
    page.locator("form.fill-editor button[type=submit]").click()
    member.wait_for_navigation(f"/de{forum_post.get_absolute_url()}")
    assert "content=%3Cp%3Eneu%3C%2Fp%3E" in member.requests[-1][2]


def test_html_view_is_submitted_as_typed(member, forum_post):
    page = member.open(f"/de{forum_post.get_absolute_url()}")
    page.locator(".ql-editor").wait_for()
    page.locator("button[aria-label^=HTML]").click()
    page.locator("textarea.quill-html-source").fill("<p>roh</p>")
    page.locator("form.fill-editor button[type=submit]").click()
    member.wait_for_navigation(f"/de{forum_post.get_absolute_url()}")
    assert "content=%3Cp%3Eroh%3C%2Fp%3E" in member.requests[-1][2]


def test_broken_editor_is_reported(member, forum_post):
    page = member.open(f"/de{forum_post.get_absolute_url()}")
    page.locator(".ql-editor").wait_for()
    logs = console_of(page)
    page.evaluate(
        "const form = document.querySelector('form.fill-editor');"
        "form.querySelector('input[name=content]').type = 'text';"
        "form.insertAdjacentHTML('beforeend', '<div class=\"content_editor\"></div>');"
        "form.requestSubmit()"
    )
    member.wait_for_navigation(f"/de{forum_post.get_absolute_url()}")
    assert "Quill instance not found" in logs and "Kein Hidden Input gefunden" in logs


def test_pages_without_editor_load_none(page):
    page.evaluate("initializeQuill()")
    expect(page.locator("script[src*=quill]")).to_have_count(0)


# ---- accordion, character counters, tour -----------------------------------------------------------


def test_accordion(member, action_type):
    page = member.open("/de/aktionen/add/")
    header = page.locator(".accordion-header").first
    wrapper = page.locator(".accordion-content-wrapper").first
    header.click()
    expect(header).to_have_attribute("aria-expanded", "true")
    page.evaluate("document.querySelector('.accordion-content').append('mehr')")
    page.set_viewport_size({"width": 1300, "height": 800})
    assert wrapper.evaluate("element => element.style.maxHeight") != "0px"
    header.click()
    expect(header).to_have_attribute("aria-expanded", "false")
    page.evaluate("document.querySelector('.accordion-content').append('noch mehr')")
    page.set_viewport_size({"width": 1400, "height": 800})
    assert wrapper.evaluate("element => element.style.maxHeight") == "0px"


def test_character_counter(member, action_type):
    page = member.open("/de/aktionen/add/")
    field = page.locator("input[maxlength='200']")
    counter = page.locator(".input-max-span").first
    expect(counter).to_have_text("0 / 200")
    field.evaluate("(input) => { input.value = 'x'.repeat(190); input.dispatchEvent(new Event('input')) }")
    expect(counter).to_have_class("input-max-span full")
    field.evaluate("(input) => { input.value = 'x'; input.dispatchEvent(new Event('input')) }")
    expect(counter).to_have_class("input-max-span")


def test_character_counter_of_an_almost_full_field(member, forum_post):
    forum_post.title = "x" * 95
    forum_post.save()
    page = member.open(f"/de/forum/edit_forum_post/{forum_post.id}/")
    expect(page.locator(".input-max-span.full").first).to_have_text("95 / 100")


def test_tour_button(member, action_type):
    page = member.open("/de/aktionen/add/")
    page.click("#start-tour")
    expect(page.locator(".tg-dialog").first).to_be_visible()


# ---- messages for the apps and the rating dialog ---------------------------------------------------


def app_page(site, user, init: str, message: str, tags: str = ""):
    site.login(user)
    site.flash(message, tags)
    page = site.prepare()
    page.add_init_script(init)
    return page


def test_rating_dialog(member, user):
    page = app_page(member, user, "", "request-review", "rating-prompt")
    page.clock.install()
    member.open("/de/support/", page)
    modal = page.locator("#rating-modal")
    page.clock.run_for(1100)
    expect(modal).to_be_visible()
    page.locator("#rating-modal-content").dispatch_event("click")
    expect(modal).to_be_visible()
    modal.dispatch_event("click")
    expect(modal).to_be_hidden()
    modal.evaluate("element => element.classList.add('visible')")
    page.click("#close-rating-modal")
    expect(modal).to_be_hidden()


def test_no_rating_dialog_without_the_tag(member, user):
    page = app_page(member, user, "", "request-review")
    member.open("/de/support/", page)
    expect(page.locator("#rating-modal")).to_be_hidden()


def test_review_request_to_the_ios_app(member, user):
    page = app_page(member, user, STANDALONE + IOS_HANDLERS, "request-review")
    member.open("/de/support/", page)
    assert page.evaluate("window.posted") == [{"reason": "requesting-review"}]


@pytest.mark.parametrize("message, warning", [("request-review", "request-review"), ("logged-in", "logged-in")])
def test_app_message_fails(member, user, message, warning):
    page = app_page(member, user, STANDALONE + FAILING_IOS_HANDLERS, message)
    logs = console_of(page)
    member.open("/de/support/", page)
    assert any(f"{warning} postMessage failed" in line for line in logs)


def test_login_is_announced_to_the_ios_app(member, user):
    page = app_page(member, user, STANDALONE + IOS_HANDLERS, "logged-in")
    member.open("/de/support/", page)
    [message] = page.evaluate("window.posted")
    assert message["user_id"] == str(user.pk) and message["registration_token"]


def test_login_in_an_app_without_message_handler(member, user):
    page = app_page(member, user, STANDALONE, "logged-in")
    logs = console_of(page)
    member.open("/de/support/", page)
    assert any("nicht verfügbar" in line for line in logs)


@pytest.mark.parametrize("message", ["logged-in", "request-review"])
def test_app_messages_in_a_normal_browser(member, user, message):
    page = app_page(member, user, IOS_HANDLERS, message)
    member.open("/de/support/", page)
    assert page.evaluate("window.posted") == []


def test_review_request_in_an_unknown_app(member, user):
    page = app_page(member, user, STANDALONE, "request-review")
    member.open("/de/support/", page)
    page.locator("h1, h2").first.click()
    assert member.navigations == []


TARGETS = """
document.body.insertAdjacentHTML('afterbegin', '<div id="targets" style="position:relative;z-index:99999">' +
    '<button id="button" type="button">b</button><a id="download" href="/de/faq/" download>d</a>' +
    '<a id="blank" href="/de/faq/" target="_blank">t</a><a id="mail" href="mailto:a@example.org">m</a>' +
    '<a id="link" href="/de/faq/" class="dont-show-loading">l</a><p id="text">text</p></div>');
"""


@pytest.mark.parametrize("target", ["#text", "#link"])
def test_review_request_in_the_android_app(make_site, user, target):
    site = make_site(user_agent=ANDROID)
    site.consent()
    page = app_page(site, user, STANDALONE, "request-review")
    site.open("/de/support/", page)
    page.evaluate(TARGETS)
    # Controls other than web links keep their own behaviour and the request waits for the next tap.
    for control in ("#button", "#download", "#blank", "#mail"):
        page.locator(control).dispatch_event("click")
    page.evaluate(
        "const text = document.getElementById('text');"
        "text.addEventListener('click', (event) => event.preventDefault(), {once: true}); text.click()"
    )
    page.wait_for_timeout(100)
    site.navigations.clear()  # the new window of the target="_blank" link went there, too
    page.locator(target).dispatch_event("click")
    if target == "#link":
        site.wait_for_navigation("/de/faq/")
    page.locator("#text").dispatch_event("click")  # asked only once
