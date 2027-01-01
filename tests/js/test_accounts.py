"""Registration and the personal settings."""

import pytest
from playwright.sync_api import expect

from tests.js.browser import wait_until

pytestmark = pytest.mark.django_db(transaction=True)

STRONG = "Abcdefg1!"
RECAPTCHA = """
window.grecaptcha = {ready: (callback) => callback(), execute: async () => 'token'};
"""


def answers(page, path: str, body: dict | None) -> list:
    """Answer requests to ``path`` with ``body`` (None: no connection) and record them."""
    sent = []

    def handle(route):
        sent.append(route.request.post_data or route.request.url)
        return route.abort() if body is None else route.fulfill(json=body)

    page.route(f"**{path}*", handle)
    return sent


def dialogs(page, accept: bool) -> list[str]:
    asked = []
    page.on("dialog", lambda dialog: (asked.append(dialog.message), dialog.accept() if accept else dialog.dismiss()))
    return asked


def register_page(site, recaptcha: bool = True):
    if recaptcha:
        site.consent()
    else:
        site.consent({"essential": True, "recaptcha": False, "timezone": False})
    page = site.prepare()
    page.add_init_script(RECAPTCHA)
    return site.open("/de/personals/register/", page)


def settings_page(site, init: str = ""):
    page = site.prepare()
    page.add_init_script(init)
    return site.open("/de/personals/settings/", page)


def submitted(site) -> list:
    return [request for request in site.requests if request[0] == "POST"]


# ---- password criteria and availability checks, shared by both pages --------------------------------


@pytest.fixture(params=["register", "settings"])
def password_page(request, make_site, user):
    """(site, page, field of the new password, submit button) of both pages with a password form."""
    site = make_site()
    if request.param == "register":
        return site, register_page(site), "password", "#register-button"
    site.consent()
    site.login(user)
    page = settings_page(site)
    return site, page, "new_password", "button[name=change_password]"


def criteria(page) -> list[str]:
    ids = ["length", "uppercase", "lowercase", "number", "punctuation"]
    return [name for name in ids if page.locator(f"#{name}").get_attribute("class") == "success-message"]


def test_password_criteria(password_page):
    _site, page, field, _button = password_page
    password = page.locator(f"[name={field}]")
    password.fill("a")
    assert criteria(page) == ["lowercase"]
    password.fill(STRONG)
    assert criteria(page) == ["length", "uppercase", "lowercase", "number", "punctuation"]
    password.fill("")
    assert criteria(page) == []


def test_password_can_be_shown_while_pressed(password_page):
    _site, page, field, _button = password_page
    link, password = page.locator("#showPassword"), page.locator(f"#{field}")
    for down, up in [("mousedown", "mouseup"), ("touchstart", "touchend")]:
        link.dispatch_event(down)
        expect(password).to_have_attribute("type", "text")
        link.dispatch_event(up)
        expect(password).to_have_attribute("type", "password")


@pytest.mark.parametrize("field, path", [("username", "/check-username/"), ("email", "/check-email/")])
def test_availability_is_checked(password_page, field, path):
    _site, page, _field, _button = password_page
    if page.locator(f"#new_{field}").count():
        field = f"new_{field}"
    control = page.locator(f"#{field}")
    message = page.locator(f"#{path.strip('/').split('-')[1]}-feedback")
    for exists, color in [(True, "red"), (False, "green")]:
        sent = answers(page, path, {"exists": exists})
        control.fill(f"neu{int(exists)}@example.org")
        expect(message).to_have_css("color", {"red": "rgb(255, 0, 0)", "green": "rgb(0, 128, 0)"}[color])
        assert len(sent) == 1
        page.unroute_all()
    control.fill("")
    expect(message).to_have_text("")


def test_username_check_without_connection(make_site):
    page = register_page(make_site())
    answers(page, "/check-username/", None)
    page.locator("#username").fill("neu")
    expect(page.locator("#username-feedback")).to_contain_text("Fehler beim Überprüfen")


def fill_required(page, field: str, password: str) -> None:
    """Fill the password form, which the browser only submits with its required fields."""
    if field == "password":
        page.locator("#username").fill("neu")
    page.locator(f"#{field}").fill(password)


def sent_passwords(site) -> list:
    return [body for method, _url, body in site.requests if method == "POST" and "password=" in (body or "")]


@pytest.mark.parametrize("password, accept, sent", [("abc", True, 1), ("abc", False, 0), (STRONG, False, 1)])
def test_weak_password_needs_confirmation(password_page, password, accept, sent):
    site, page, field, button = password_page
    asked = dialogs(page, accept)
    fill_required(page, field, password)
    page.locator(button).dispatch_event("click")
    page.wait_for_timeout(300)
    assert len(asked) == (0 if password == STRONG else 1)
    assert len(sent_passwords(site)) == sent


def test_password_that_became_weak_again_needs_confirmation(password_page):
    _site, page, field, button = password_page
    asked = dialogs(page, accept=False)
    fill_required(page, field, STRONG)
    fill_required(page, field, "abc")
    page.locator(button).dispatch_event("click")
    page.wait_for_timeout(300)
    assert len(asked) == 1


# ---- registration ----------------------------------------------------------------------------------


def submit_registration(page) -> None:
    page.on("dialog", lambda dialog: dialog.accept())
    fill_required(page, "password", STRONG)
    page.locator("#register-button").dispatch_event("click")


def test_registration_sends_the_recaptcha_token(make_site):
    site = make_site()
    page = register_page(site)
    submit_registration(page)
    site.wait_for_navigation("/de/personals/register/")
    assert "recaptchaToken=token" in sent_passwords(site)[-1]


@pytest.mark.parametrize(
    "setup, logged",
    [
        ("() => { grecaptcha.execute = async () => ''; }", "kein Token"),
        ("() => { grecaptcha.execute = async () => { throw new Error('offline'); }; }", "Fehler bei reCAPTCHA"),
        ("() => document.getElementById('recaptchaToken').remove()", "nicht gefunden"),
    ],
)
def test_registration_without_a_token(make_site, setup, logged):
    site = make_site()
    page = register_page(site)
    logs = []
    page.on("console", lambda entry: logs.append(entry.text))
    page.evaluate(setup)
    submit_registration(page)
    page.wait_for_timeout(300)
    assert any(logged in line for line in logs)
    assert sent_passwords(site) == []


def test_registration_needs_the_recaptcha_cookies(make_site):
    page = register_page(make_site(), recaptcha=False)
    expect(page.locator("#register-button")).to_be_disabled()


def test_address_fragment_is_removed_after_a_message(member):
    member.flash("Angemeldet")
    page = member.open("/de/personals/settings/#_=_")
    wait_until(page, "location.hash === ''")


# ---- settings --------------------------------------------------------------------------------------


@pytest.mark.parametrize("value", [True, False])
def test_settings_checkboxes_show_the_stored_values(member, value):
    page = member.prepare()
    for name, key in [("email", "mailinglist"), ("newsletter", "newsletter"), ("block_data", "block_data_settings")]:
        answers(page, f"/get_{name}_settings/", {key: value})
    member.open("/de/personals/settings/", page)
    for box in ["mailinglist_checkbox", "newsletter_checkbox", "block_data_checkbox"]:
        expect(page.locator(f"#{box}")).to_be_checked(checked=value)


@pytest.mark.parametrize("zone, selected", [("Asia/Tokyo", "Asia/Tokyo"), ("Mars/Olympus", "Europe/Berlin")])
def test_browser_time_zone_is_taken_over(member, zone, selected):
    page = settings_page(member)
    page.evaluate(f"() => {{ window.cqLocale = {{...cqLocale, browserTimeZone: () => '{zone}'}}; }}")
    page.locator("[data-use-browser-time-zone]").dispatch_event("click")
    expect(page.locator("#time_zone")).to_have_value(selected)


def test_messages_scroll_to_the_top(member):
    member.flash("Gespeichert")
    page = member.prepare()
    page.add_init_script("window.scrolledTo = []; window.scrollTo = (options) => window.scrolledTo.push(options.top);")
    member.open("/de/personals/settings/#email_h3", page)
    wait_until(page, "location.hash === '' && window.scrolledTo.includes(0)")
