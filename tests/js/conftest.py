import pytest
from allauth.socialaccount.models import SocialApp
from django.conf import settings
from django.contrib.sites.models import Site as SiteModel
from playwright.sync_api import sync_playwright
from pytest_django.live_server_helper import LiveServer

from tests.js.browser import Site


@pytest.fixture(scope="package")
def chromium():
    with pytest.MonkeyPatch.context() as patch:
        # Playwright's sync API runs an event loop in this thread; the tests still use the ORM synchronously.
        patch.setenv("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            yield browser
            browser.close()


@pytest.fixture(scope="session")
def live_server(request):
    """pytest-django's live server, started with the request lock in front of all other middleware."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "MIDDLEWARE", ["tests.js.middleware.OneRequestAtATime", *settings.MIDDLEWARE])
        server = LiveServer("localhost")
        request.addfinalizer(server.stop)
        yield server


@pytest.fixture
def social_apps(db):
    """The login and registration pages link to Google (Apple is configured in the settings)."""
    app = SocialApp.objects.create(provider="google", name="google", client_id="id", secret="s")
    app.sites.add(SiteModel.objects.get_current())


@pytest.fixture
def make_site(chromium, live_server, worldwide, levels, no_push, social_apps):
    """``make_site(**context_options)``; every page must run without uncaught JavaScript errors."""
    sites = []

    def _make(**options):
        options.setdefault("viewport", {"width": 1400, "height": 900})
        options.setdefault("locale", "de-DE")
        sites.append(Site(chromium, live_server.url, **options))
        return sites[-1]

    yield _make
    errors = [error for site in sites for error in site.errors]
    for site in sites:
        site.close()
    assert errors == []


@pytest.fixture
def site(make_site):
    site = make_site()
    site.consent()
    return site


@pytest.fixture
def member(site, user):
    """``site`` with ``user`` logged in."""
    site.login(user)
    return site
