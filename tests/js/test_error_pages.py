"""The error pages and the offline page."""

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize(
    "template, button, target",
    [
        ("400.html", "#home", "/"),
        ("403.html", "#home", "/"),
        ("404.html", "#home", "/"),
        ("csrf.html", "#home", "/"),
        ("5xx.html", "#home", "/"),
        ("400.html", "#retry", "/__template__/page"),
        ("csrf.html", "#reload", "/__template__/page"),
    ],
)
def test_buttons(site, template, button, target):
    page = site.open_template(template)
    page.locator(button).dispatch_event("click")
    site.wait_for_navigation(target)


@pytest.mark.parametrize("template", ["403.html", "404.html"])
def test_back_button(site, template):
    page = site.open_template(template)
    page.evaluate("() => { history.back = () => { window.wentBack = true; }; }")
    page.locator("#back").click()
    assert page.evaluate("window.wentBack")


def server(page, status: int | None):
    """Answer the reachability check with ``status`` (None: no connection)."""

    def handle(route):
        if route.request.method != "HEAD":
            return route.fallback()
        return route.abort() if status is None else route.fulfill(status=status)

    page.route("**/", handle)


@pytest.mark.parametrize("status", [503, None])
def test_server_still_down(site, status):
    page = site.open_template("5xx.html")
    server(page, status)
    page.locator("#retry").click()
    expect(page.locator("#status-text")).to_contain_text("weiterhin nicht erreichbar")
    assert site.navigations == []


def test_server_back_up(site):
    page = site.open_template("5xx.html")
    server(page, 200)
    page.locator("#retry").click()
    site.wait_for_navigation("/__template__/page")


@pytest.mark.parametrize("status", [503, None])
def test_offline_page_without_server(site, status):
    page = site.open("/de/offline/")
    server(page, status)
    page.locator("#retry").click()
    expect(page.locator("#net-state")).to_contain_text("Noch keine Verbindung")


def test_offline_page_without_network(site):
    page = site.open("/de/offline/")
    page.context.set_offline(True)
    expect(page.locator("#net-state")).to_have_text("Du bist offline")
    page.locator("#retry").click()
    expect(page.locator("#net-state")).to_contain_text("Noch keine Verbindung")
    page.context.set_offline(False)


def test_offline_page_reloads_when_the_network_returns(site):
    page = site.open("/de/offline/")
    server(page, 200)
    page.evaluate("window.dispatchEvent(new Event('online'))")
    site.wait_for_navigation("/de/offline/")


def test_offline_page_network_help(site):
    page = site.open("/de/offline/")
    asked = []
    page.on("dialog", lambda dialog: (asked.append(dialog.message), dialog.accept()))
    page.locator("#diagnose").click()
    assert "Netzwerk" in asked[0]


@pytest.mark.parametrize(
    "path, box", [("5xx.html", "#status-text"), ("/de/offline/", "#net-state")], ids=["server error", "offline"]
)
def test_server_that_never_answers(site, path, box):
    page = site.open_template(path) if path.endswith(".html") else site.open(path)
    page.clock.install()
    page.route("**/", lambda route: None if route.request.method == "HEAD" else route.fallback())
    with page.expect_request(lambda request: request.method == "HEAD"):
        page.locator("#retry").click()
    page.clock.run_for(3000)
    expect(page.locator(box)).to_contain_text("Verbindung" if box == "#net-state" else "nicht erreichbar")
