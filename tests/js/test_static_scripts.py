"""static/js: locale formatting, cookie consent, the Christmas theme, confetti and the content wizard."""

import json
import time

import pytest
from playwright.sync_api import expect

from tests.js.browser import ALL_CONSENT

pytestmark = pytest.mark.django_db(transaction=True)

NOTHING = {"essential": True, "recaptcha": False, "timezone": False}


def stored_consent(page) -> dict | None:
    return page.evaluate("JSON.parse(localStorage.getItem('cookieConsent'))")


def cookie(site, name: str) -> str | None:
    return next((item["value"] for item in site.context.cookies() if item["name"] == name), None)


# ---- locale.js -------------------------------------------------------------------------------------


def test_locale_formats_in_the_page_language(make_site):
    page = make_site(timezone_id="America/New_York").open("/de/")
    assert page.evaluate("cqLocale.formatNumber(1234.5)") == "1.234,5"
    assert page.evaluate("cqLocale.parseNumber(' 12,5 ')") == 12.5
    assert page.evaluate("cqLocale.parseNumber('7')") == 7
    assert page.evaluate("['12.5', '1,2,3', '-1', 'abc', ''].every((text) => Number.isNaN(cqLocale.parseNumber(text)))")
    assert page.evaluate("cqLocale.formatDate('2025-03-01')") == "01.03.25"
    assert page.evaluate("cqLocale.formatDate('2025-03-01', {month: 'long'})") == "März"
    assert page.evaluate("cqLocale.formatDateTime('2025-03-01T12:00:00Z', {timeStyle: 'short'})") == "13:00"
    assert page.evaluate("cqLocale.browserTimeZone()") == "America/New_York"
    assert page.evaluate("cqLocale.isRtl") is False


def test_locale_without_language_or_time_zone(make_site):
    site = make_site(timezone_id="Europe/Berlin")
    site.serve("/bare", '<html dir="rtl"><script src="/static/js/locale.js"></script></html>')
    page = site.prepare()
    page.add_init_script(
        "Intl.DateTimeFormat.prototype.resolvedOptions = () => ({});"
        "localStorage.setItem('cookieConsent', '{\"timezone\": true}');"
    )
    site.open("/bare", page)
    assert page.evaluate("[cqLocale.language, cqLocale.timeZone, cqLocale.browserTimeZone(), cqLocale.isRtl]") == [
        None,
        None,
        "",
        True,
    ]
    assert cookie(site, "cq_time_zone") is None


@pytest.mark.parametrize("stored", ["not json", "null", '{"timezone": false}'])
def test_time_zone_cookie_is_removed_without_consent(make_site, stored):
    site = make_site()
    site.context.add_cookies([{"name": "cq_time_zone", "value": "Europe%2FParis", "url": site.base_url}])
    site.serve("/bare", "<html lang='de'><script src='/static/js/locale.js'></script></html>")
    page = site.prepare()
    page.add_init_script(f"localStorage.setItem('cookieConsent', {json.dumps(stored)})")
    site.open("/bare", page)
    assert cookie(site, "cq_time_zone") is None


def test_time_zone_cookie_is_secure_on_https(make_site):
    site = make_site(timezone_id="Europe/Berlin")
    site.consent()
    page = site.open_secure("<html lang='de'><script src='/static/js/locale.js'></script></html>")
    [time_zone] = [item for item in site.context.cookies(page.url) if item["name"] == "cq_time_zone"]
    assert time_zone["secure"]


def test_time_zone_cookie_follows_consent(make_site):
    site = make_site(timezone_id="Asia/Tokyo")
    site.consent()
    page = site.open("/de/")
    assert cookie(site, "cq_time_zone") == "Asia%2FTokyo"
    page.evaluate("document.dispatchEvent(new CustomEvent('cq:consent-changed'))")  # unchanged: stays
    assert cookie(site, "cq_time_zone") == "Asia%2FTokyo"


# ---- cookie-consent.js -----------------------------------------------------------------------------


def test_banner_accept_all(make_site):
    site = make_site()
    page = site.open("/de/")
    page.click("#btn-accept")
    expect(page.locator("#cookie-banner")).to_have_count(0)
    assert stored_consent(page) == ALL_CONSENT
    site.wait_for_navigation("/de/")  # reload
    assert page.evaluate("getCookiePreferences()") == ALL_CONSENT


def test_banner_reject_all(make_site):
    page = make_site().open("/de/")
    page.click("#btn-reject")
    assert stored_consent(page) == NOTHING
    saved_at = page.evaluate("Number(localStorage.getItem('cookieConsentSavedAt'))")
    assert abs(saved_at / 1000 - time.time()) < 60


def test_banner_detailed_settings(make_site):
    page = make_site().open("/de/")
    assert page.evaluate("getCookiePreferences()") == {}
    panel = page.locator("#settings-panel")
    page.click("#btn-settings")
    expect(panel).to_be_visible()
    explanation = page.locator("#timezone-expl")
    page.click("[data-target=timezone-expl]")
    expect(explanation).to_be_visible()
    page.click("[data-target=timezone-expl]")
    expect(explanation).to_be_hidden()
    page.click("#btn-settings")
    expect(panel).to_be_hidden()
    page.click("#btn-settings")
    expect(page.locator("#essential")).to_be_disabled()
    page.check("#timezone")
    page.click("#btn-save")
    assert stored_consent(page) == {**NOTHING, "timezone": True}


def test_cookie_settings_can_be_reopened(site):
    page = site.open("/de/")
    expect(page.locator("#cookie-banner")).to_have_count(0)
    page.click("#cookie-reset")
    expect(page.locator("#cookie-banner")).to_be_visible()
    assert stored_consent(page) is None
    page.evaluate("openCookieSettings()")  # already open
    expect(page.locator("#cookie-banner")).to_have_count(1)
    page.click("#btn-reject")
    page.evaluate("document.body.insertAdjacentHTML('beforeend', '<a href=\"#x\" data-open-cookie-settings>c</a>')")
    page.locator("a[href='#x']").dispatch_event("click")
    expect(page.locator("#cookie-banner")).to_be_visible()


@pytest.mark.parametrize(
    "stored, saved_at, banner",
    [
        (ALL_CONSENT, None, False),  # saved before the date was recorded
        (ALL_CONSENT, 1000, True),  # older than six months
        ({"essential": True}, None, True),  # a category did not exist yet
        ("broken", None, True),
    ],
)
def test_stored_consent_validity(make_site, stored, saved_at, banner):
    site = make_site()
    value = stored if isinstance(stored, str) else json.dumps(stored)
    script = f"localStorage.setItem('cookieConsent', {json.dumps(value)});"
    if saved_at:
        script += f"localStorage.setItem('cookieConsentSavedAt', '{saved_at}');"
    site.context.add_init_script(script)
    page = site.open("/de/")
    expect(page.locator("#cookie-banner")).to_have_count(1 if banner else 0)


BLOCKED = """
    const add = (id, content, extra = {}) => {
        const element = document.createElement('div');
        element.className = 'cookie-blocked';
        element.id = id;
        Object.assign(element.dataset, {requires: 'recaptcha', content, ...extra});
        document.body.appendChild(element);
    };
    add('script', '<script src="/static/js/confetti.js"></script>');
    add('unknown', '<script>alert(1)</script>');
    add('style', '<link href="/static/x.css" rel="stylesheet">');
    add('badlink', '<link rel="icon">');
    add('html', '<b>allowed</b>');
    add('text', '<i>x</i>', {text: 'Please allow', important: 'true'});
"""


def test_blocked_elements_are_loaded_after_consent(site):
    page = site.open("/de/")
    logs = []
    page.on("console", lambda message: logs.append(message.text))
    page.evaluate(BLOCKED)
    page.evaluate("handleCookieBlocks({recaptcha: true})")
    expect(page.locator("#html b")).to_have_text("allowed")
    expect(page.locator("#confetti-canvas")).to_have_count(1)
    expect(page.locator("head link[href='/static/x.css']")).to_have_count(1)
    assert any("Unbekanntes Skriptformat" in line for line in logs)
    assert any("Error matching link" in line for line in logs)


def test_blocked_elements_show_a_notice_without_consent(site):
    page = site.open("/de/")
    page.evaluate(BLOCKED)
    page.evaluate("handleCookieBlocks({recaptcha: false})")
    expect(page.locator("#html .cookie-forbidden-div")).to_contain_text("'recaptcha'-Cookies")
    expect(page.locator("#text .cookie-forbidden-div.important")).to_have_text("Please allow")


# ---- christmas.js ----------------------------------------------------------------------------------


def christmas(site, init: str = "", html: str = "<style nonce='abc'></style>") -> object:
    site.serve(
        "/xmas",
        f"<html><head>{html}</head><body><footer></footer><script>window.gettext = (text) => text;</script>"
        "<script src='/static/js/christmas.js'></script></body></html>",
    )
    page = site.prepare()
    page.add_init_script(init)
    return site.open("/xmas", page)


PRIMARY = "document.documentElement.style.getPropertyValue('--color-header-bg')"


def test_christmas_theme_with_snow(make_site):
    page = christmas(make_site())
    expect(page.locator("#xmas-snow")).to_have_count(1)
    assert page.evaluate(PRIMARY) == "#1c6030"
    assert page.evaluate("document.adoptedStyleSheets.length") == 1
    page.set_viewport_size({"width": 300, "height": 300})  # fewer flakes
    page.set_viewport_size({"width": 900, "height": 900})
    page.wait_for_timeout(200)


def test_christmas_snow_flakes_restart_at_the_top(make_site):
    page = christmas(make_site(viewport={"width": 1400, "height": 20}), "Math.random = () => 0.999;")
    page.wait_for_timeout(600)
    expect(page.locator("#xmas-snow")).to_have_count(1)


def test_christmas_without_motion(make_site):
    page = christmas(make_site(reduced_motion="reduce"))
    expect(page.locator("#xmas-snow")).to_have_count(0)
    assert page.evaluate(PRIMARY) == "#1c6030"


@pytest.mark.parametrize("html", ["<style nonce='abc'></style>", "<style nonce=''></style>", ""])
def test_christmas_without_constructable_stylesheets(make_site, html):
    page = christmas(make_site(), "delete CSSStyleSheet.prototype.replaceSync;", html)
    assert page.evaluate("[...document.querySelectorAll('style')].some((s) => s.textContent.includes('#xmas-snow'))")


def test_christmas_switched_off_and_blocked_storage(make_site):
    page = christmas(make_site(), "localStorage.setItem('cq-christmas', 'off')")
    expect(page.locator("#xmas-snow")).to_have_count(0)
    page = christmas(make_site(), "Storage.prototype.getItem = () => { throw new Error('blocked'); };")
    expect(page.locator("#xmas-snow")).to_have_count(1)


def test_christmas_waits_for_the_document_and_loads_once(make_site):
    site = make_site()
    site.serve("/head", "<html><head><script>window.gettext = (t) => t;</script>"
               "<script src='/static/js/christmas.js'></script></head><body></body></html>")  # fmt: skip
    expect(site.open("/head").locator("#xmas-snow")).to_have_count(1)
    site.serve(
        "/twice", "<html><body><button id='xmas-toggle'></button><script src='/static/js/christmas.js'></script>"
    )
    page = site.open("/twice")
    expect(page.locator("#xmas-snow")).to_have_count(0)


def test_christmas_starts_at_once_when_loaded_late(make_site):
    # The base template only includes the script in December, so the other pages do not cover this all year round.
    site = make_site()
    site.serve("/late", "<html><body><script>window.gettext = (text) => text;</script></body></html>")
    page = site.open("/late")
    page.add_script_tag(url="/static/js/christmas.js")
    expect(page.locator("#xmas-snow")).to_have_count(1)


# ---- confetti.js -----------------------------------------------------------------------------------


def test_confetti_runs_for_five_seconds(make_site):
    site = make_site()
    site.serve("/confetti", "<html><body><script src='/static/js/confetti.js'></script></body></html>")
    page = site.prepare()
    page.clock.install()
    site.open("/confetti", page)
    page.evaluate("startConfetti()")
    page.evaluate("startConfetti()")  # already animating
    assert page.evaluate("[confettiParticles.length, isAnimating]") == [300, True]
    page.clock.run_for(100)
    page.clock.run_for(6000)
    assert page.evaluate("[confettiParticles.length, isAnimating]") == [0, False]


# ---- content-wizard.js -----------------------------------------------------------------------------


@pytest.fixture
def forum_category():
    from forum.models import Category

    return Category.objects.create(title="Fragen")


def step(page, key: str):
    return page.locator(f"#wizard-step-{key}")


def next_step(page, key: str) -> None:
    step(page, key).locator("[data-wizard-next]").click()


def test_wizard_walks_through_the_steps(member, forum_category):
    page = member.open("/de/forum/add_forum_post/")
    expect(page.locator("[data-wizard-progress]")).to_have_text("Schritt 1 von 3")
    select_all = page.locator("[data-wizard-select-all]")
    page.locator("input[name=languages][value=de]").dispatch_event("click")
    next_step(page, "languages")
    expect(step(page, "languages").locator(".wizard-step-error")).to_be_visible()
    next_step(page, "languages")  # the notice is reused
    expect(page.locator(".wizard-step-error")).to_have_count(1)
    select_all.dispatch_event("click")
    expect(page.locator("[data-wizard-progress]")).not_to_have_text("Schritt 1 von 3")
    select_all.dispatch_event("click")
    page.locator("input[name=languages][value=de]").dispatch_event("click")
    assert select_all.evaluate("box => box.indeterminate")

    next_step(page, "languages")
    expect(step(page, "de")).to_be_visible()
    expect(page.locator(".wizard-step-error")).to_have_count(0)
    next_step(page, "de")
    expect(step(page, "de").locator(".wizard-step-error")).to_be_visible()  # empty title
    step(page, "de").locator("input[name=de-title]").fill("Frage")
    step(page, "de").locator(".ql-editor").wait_for()
    next_step(page, "de")
    expect(step(page, "de").locator(".wizard-step-error")).to_be_visible()  # empty editor

    # The HTML view of the editor counts as well.
    step(page, "de").locator("button[aria-label^=HTML]").click()
    source = step(page, "de").locator("textarea.quill-html-source")
    source.fill("<p>&nbsp;</p>")
    next_step(page, "de")
    expect(source).to_be_focused()
    source.fill("<p>Inhalt</p>")
    next_step(page, "de")
    expect(step(page, "details")).to_be_visible()

    next_step_back = step(page, "details").locator("[data-wizard-back]")
    next_step_back.click()
    expect(step(page, "de")).to_be_visible()


def test_wizard_without_a_select_all_box(member, forum_category):
    page = member.open("/de/forum/add_forum_post/")
    page.evaluate(
        "document.querySelector('[data-wizard-select-all]').closest('label').remove();"
        "const form = document.querySelector('[data-content-wizard]');"
        "const copy = form.cloneNode(true); form.replaceWith(copy);"
        "document.dispatchEvent(new Event('DOMContentLoaded'));"
    )
    page.locator("input[name=languages][value=en]").dispatch_event("click")
    expect(page.locator("[data-wizard-progress]")).to_have_text("Schritt 1 von 4")


def test_wizard_checks_the_browser_validity(member, forum_category):
    page = member.open("/de/forum/add_forum_post/")
    page.evaluate("document.querySelector('#wizard-step-de input[name=de-title]').setAttribute('pattern', 'a+')")
    next_step(page, "languages")
    step(page, "de").locator(".ql-editor").fill("Inhalt")
    step(page, "de").locator("input[name=de-title]").fill("b")
    next_step(page, "de")
    expect(step(page, "de")).to_be_visible()


def test_wizard_opens_the_first_step_with_an_error(member, forum_category):
    page = member.prepare()
    member.open("/de/forum/add_forum_post/", page)
    page.evaluate(
        "const form = document.querySelector('[data-content-wizard]');"
        "form.dataset.initialStep = 'details';"
        "form.insertAdjacentHTML('afterbegin', '<div data-wizard-error-summary tabindex=\"-1\">"
        '<a data-wizard-goto href="#wizard-step-languages">l</a>'
        '<a data-wizard-goto href="#wizard-step-en">en</a></div>\');'
        "document.dispatchEvent(new Event('DOMContentLoaded'));"
    )
    expect(step(page, "details")).to_be_visible()
    expect(page.locator("[data-wizard-error-summary]")).to_be_focused()
    page.locator("[data-wizard-goto]").first.click()
    expect(step(page, "languages")).to_be_visible()
    page.locator("[data-wizard-goto]").last.click()  # English is not chosen: the normal link is followed
    expect(step(page, "languages")).to_be_visible()
    assert page.evaluate("location.hash") == "#wizard-step-en"
