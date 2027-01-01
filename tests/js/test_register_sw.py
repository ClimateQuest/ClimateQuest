"""static/pwa/register_sw.js: registering the service worker and telling the server about the push subscription."""

import json

import pytest
from playwright.sync_api import expect

from tests.js.browser import wait_until

pytestmark = pytest.mark.django_db(transaction=True)

# Stand-ins for the push APIs of a browser; ``options`` switches single features off or makes them fail.
BROWSER_FAKES = """
(options) => {
    window.log = [];
    window.warnings = [];
    console.warn = (text, error) => warnings.push(error.message);
    const subscription = {endpoint: 'https://push.example/abc', toJSON: () => ({endpoint: 'https://push.example/abc'})};
    const pushManager = {
        getSubscription: async () => (options.subscribed ? subscription : null),
        subscribe: async (settings) => {
            log.push(['subscribe', settings.applicationServerKey ? [...settings.applicationServerKey] : null]);
            if (options.declined) throw new Error('declined');
            return subscription;
        },
    };
    const registration = options.noNotifications ? {pushManager} : {pushManager, showNotification: () => {}};
    const serviceWorker = {
        register: async (url) => {
            if (options.refused) throw new Error('refused');
            log.push(['register', url]);
        },
        ready: Promise.resolve(registration),
    };
    if (options.noServiceWorker) delete Navigator.prototype.serviceWorker;
    else Object.defineProperty(navigator, 'serviceWorker', {value: serviceWorker});
    window.Notification = {
        permission: options.permission || 'granted',
        requestPermission: async () => log.push(['permission']),
    };
    if (options.noPushManager) delete window.PushManager;
    else window.PushManager = window.PushManager || {};
    if (options.blockedStorage) {
        Storage.prototype.getItem = Storage.prototype.setItem = () => { throw new Error('blocked'); };
    }
    window.fetch = async (url, init) => {
        log.push(['post', url, init.headers['X-CSRF-Token'], JSON.parse(init.body)]);
        return {ok: !options.rejected};
    };
}
"""

REGISTER = ["register", "/sw.js"]


def run(site, key: str = "AQID-_8", **options):
    """A page with the meta tags of the base template that has run register_sw.js."""
    site.serve(
        "/push",
        f"<html><head><meta charset='utf-8'><meta name='vapid-key' content='{key}'><meta name='cq-user-id' content='7'></head>"
        "<body><input name='csrfmiddlewaretoken' value='token'></body></html>",
    )
    page = site.prepare()
    page.add_init_script(f"({BROWSER_FAKES})({json.dumps(options)})")
    site.open("/push", page)
    page.add_script_tag(url="/static/pwa/register_sw.js")
    page.wait_for_timeout(100)  # the fakes answer at once; this only lets the promise chain finish
    return page


def steps(page) -> list[str]:
    return [entry[0] for entry in page.evaluate("log")]


def test_new_subscription_is_sent_to_the_server_once(site):
    page = run(site)
    register, subscribe, post = page.evaluate("log")
    assert register == REGISTER
    assert subscribe == ["subscribe", [1, 2, 3, 251, 255]]  # the URL-safe base64 VAPID key
    assert post[1:3] == ["/webpush/save_information", "token"]
    assert post[3]["status_type"] == "subscribe"
    assert post[3]["subscription"] == {"endpoint": "https://push.example/abc"}
    assert post[3]["browser"] in {"chrome", "safari"}
    assert page.evaluate("localStorage.getItem('push-subscription-synced')") == "7|https://push.example/abc"
    assert steps(run(site, subscribed=True)) == ["register"]  # the server already knows it


def test_subscription_without_a_server_key(site):
    page = run(site, key="")
    assert page.evaluate("log")[1] == ["subscribe", None]


def test_subscription_is_sent_again_after_the_server_rejected_it(site):
    assert steps(run(site, subscribed=True, rejected=True)) == ["register", "post"]
    assert steps(run(site, subscribed=True)) == ["register", "post"]


def test_page_without_user_meta_tag(site):
    site.serve(
        "/push",
        "<html><head><meta charset='utf-8'></head><body><input name='csrfmiddlewaretoken' value='token'></body></html>",
    )
    page = site.prepare()
    page.add_init_script(f"({BROWSER_FAKES})({json.dumps({'subscribed': True})})")
    site.open("/push", page)
    page.add_script_tag(url="/static/pwa/register_sw.js")
    wait_until(page, "localStorage.getItem('push-subscription-synced') === '|https://push.example/abc'")


def test_blocked_storage_syncs_every_time(site):
    page = run(site, subscribed=True, blockedStorage=True)
    assert steps(page) == ["register", "post"]
    expect(page.locator("body")).to_be_attached()
    assert page.evaluate("warnings") == []


def test_permission_is_requested_when_undecided(site):
    assert steps(run(site, permission="default")) == ["register", "permission", "subscribe", "post"]


@pytest.mark.parametrize(
    "options, expected",
    [
        ({"noServiceWorker": True}, []),
        ({"noNotifications": True}, ["register"]),
        ({"permission": "denied"}, ["register"]),
        ({"noPushManager": True}, ["register"]),
    ],
)
def test_browsers_that_cannot_receive_push(site, options, expected):
    page = run(site, **options)
    assert steps(page) == expected
    assert page.evaluate("warnings") == []


@pytest.mark.parametrize("failure, expected", [("refused", []), ("declined", ["register", "subscribe"])])
def test_failures_are_not_uncaught_errors(site, failure, expected):
    page = run(site, **{failure: True})  # the site fixture fails on uncaught errors
    assert steps(page) == expected
    assert page.evaluate("warnings") == [failure]
