"""templates/sw.js, run with stand-ins for the service worker globals (coverage cannot reach a real worker)."""

import pytest
from django.template.loader import render_to_string

pytestmark = pytest.mark.django_db(transaction=True)

WORKER_GLOBALS = """
window.handlers = {};
window.log = [];
self.addEventListener = (type, handler) => { handlers[type] = handler; };
self.skipWaiting = () => log.push('skipWaiting');
self.registration = {
    navigationPreload: {enable: async () => log.push('preload enabled')},
    showNotification: async (head, options) => log.push([head, options.body, options.data.url]),
};
window.store = {};
Object.defineProperty(window, 'caches', {value: {open: async (name) => ({
    addAll: async (urls) => log.push([name, urls]),
    match: async (url) => `cached ${url}`,
})}});
window.windows = [];
window.clients = {
    matchAll: async () => windows,
    openWindow: async (url) => log.push(['open', url]),
};
window.fire = async (type, event) => {
    const pending = [];
    event.waitUntil = (promise) => pending.push(promise);
    event.respondWith = (promise) => pending.push(promise);
    await handlers[type](event);
    return (await Promise.all(pending))[0];
};
"""


@pytest.fixture
def worker(site):
    """A page that has run the service worker script."""
    page = site.prepare()  # before rendering, so the coverage knows which template the script stems from
    source = render_to_string("sw.js", {"language_choices": [{"code": "de"}, {"code": "en"}], "LANGUAGE_CODE": "de"})
    site.serve("/worker", f"<html><script>{WORKER_GLOBALS}</script><script src='/sw-under-test.js'></script></html>")
    site.serve("/sw-under-test.js", source, "text/javascript")
    return site.open("/worker", page)


def log(page) -> list:
    return page.evaluate("log")


def test_skip_waiting_message(worker):
    for data in ["null", "{type: 'OTHER'}", "{type: 'SKIP_WAITING'}"]:
        worker.evaluate(f"fire('message', {{data: {data}}})")
    assert log(worker) == ["skipWaiting"]


def test_offline_pages_are_cached_on_install(worker):
    worker.evaluate("fire('install', {})")
    [[_name, urls]] = log(worker)
    assert urls == ["/de/offline/", "/en/offline/"]


def test_navigation_preload(worker):
    worker.evaluate("fire('activate', {})")
    worker.evaluate("delete registration.navigationPreload; fire('activate', {})")
    assert log(worker) == ["preload enabled"]


def navigate(worker, url: str, preload: str = "undefined", network: str = "async () => 'network'"):
    return worker.evaluate(
        f"() => {{ window.fetch = {network}; return fire('fetch', {{preloadResponse: Promise.resolve({preload}),"
        f" request: {{mode: 'navigate', url: '{url}'}}}}); }}"
    )


def test_navigation(worker):
    url = "https://example.org/en/faq/"
    assert navigate(worker, url, preload="'preloaded'") == "preloaded"
    assert navigate(worker, url) == "network"
    offline = "async () => { throw new Error('offline'); }"
    assert navigate(worker, url, network=offline) == "cached /en/offline/"
    assert navigate(worker, "https://example.org/faq/", network=offline) == "cached /de/offline/"


def test_other_requests_are_left_alone(worker):
    assert worker.evaluate("fire('fetch', {request: {mode: 'cors'}})") is None


@pytest.mark.parametrize(
    "data, shown",
    [
        ({"head": "H", "body": "B", "url": "/x/"}, ["H", "B", "/x/"]),
        ({}, ["New Notification", "New notification", "/benachrichtigungen/"]),
        (None, ["New Notification", "New notification", "/benachrichtigungen/"]),
    ],
)
def test_push_message(worker, data, shown):
    worker.evaluate("(data) => fire('push', {data: data && {text: () => JSON.stringify(data)}})", data)
    assert log(worker) == [shown]


def click(worker, data: str):
    worker.evaluate(f"fire('notificationclick', {{notification: {{close: () => log.push('closed'), data: {data}}}}})")


def test_notification_click_focuses_an_open_window(worker):
    worker.evaluate(
        "windows.push({url: 'https://x/other/'}, {url: 'https://x/faq/', focus: () => log.push('focused')})"
    )
    click(worker, "{url: '/faq/'}")
    assert log(worker) == ["closed", "focused"]


def test_notification_click_opens_a_window(worker):
    click(worker, "null")
    assert log(worker) == ["closed", ["open", "/"]]
    worker.evaluate("delete clients.openWindow")
    click(worker, "{url: '/faq/'}")
    assert log(worker)[-1] == "closed"
