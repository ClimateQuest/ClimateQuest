"""A thin layer over Playwright: open pages of the live server, collect JavaScript coverage and errors."""

import json
from pathlib import Path
from urllib.parse import urldefrag, urlsplit

from django.conf import settings
from django.contrib import messages
from django.contrib.messages.storage.cookie import CookieStorage
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import Client, RequestFactory
from django.test.signals import template_rendered
from playwright.sync_api import Browser, Error, Page, Request, Route

from tests.js import coverage

ALL_CONSENT = {"essential": True, "recaptcha": True, "timezone": True}
STATIC_PREFIXES = tuple(f"/static/{directory}/" for directory in coverage.STATIC_DIRS)
TEMPLATE_PATH = "/__template__/"
SECURE_ORIGIN = "https://secure.test"


def _is_top_level(request: Request) -> bool:
    try:
        return request.frame.parent_frame is None
    except Error:  # a new window (target="_blank") has no frame yet
        return True


def wait_until(page: Page, expression: str, timeout_ms: int = 5000) -> None:
    """Wait until the JavaScript ``expression`` is true.

    Use this instead of ``page.wait_for_function``: that one evaluates a string inside the page, which the content
    security policy forbids, so it fails whenever the expression is not already true on the first check.
    """
    for _attempt in range(timeout_ms // 20):
        if page.evaluate(expression):
            return
        page.wait_for_timeout(20)
    raise AssertionError(f"never became true: {expression}")


class Site:
    """One browser context (its own cookies and storage) on the live server.

    Only ``open`` loads documents. Navigations started by a page (links, forms, ``location``) are recorded in
    ``navigations`` and answered with "204 No Content", so the page and its coverage data stay alive.
    """

    def __init__(self, browser: Browser, base_url: str, **context_options):
        self.base_url = base_url
        self.context = browser.new_context(base_url=base_url, service_workers="block", **context_options)
        self.context.route("**/*", self._route)
        self.navigations: list[str] = []
        self.requests: list[tuple[str, str, str | None]] = []
        self.errors: list[str] = []
        self.page: Page | None = None
        self._allowed_document = None
        self._scripts: dict[str, str] = {}
        self._templates: set[str] = set()
        self._documents: dict[str, tuple[str, str]] = {}
        template_rendered.connect(self._template_rendered)

    def _template_rendered(self, sender, template, **kwargs) -> None:
        path = Path(template.origin.name)
        if path.is_relative_to(coverage.ROOT):
            self._templates.add(str(path.relative_to(coverage.ROOT)))

    def _route(self, route: Route) -> None:
        request = route.request
        if request.is_navigation_request() and _is_top_level(request):
            if request.url != self._allowed_document:
                self.navigations.append(request.url.removeprefix(self.base_url))
                self.requests.append((request.method, request.url, request.post_data))
                route.fulfill(status=204)
                return
            self._allowed_document = None
        if document := self._documents.get(request.url):
            route.fulfill(body=document[0], content_type=document[1])
            return
        if request.url.startswith(f"{SECURE_ORIGIN}/static/"):
            file = coverage.ROOT / urlsplit(request.url).path.lstrip("/")
            route.fulfill(path=file)
            return
        if not request.url.startswith(self.base_url):
            route.abort()  # no test depends on the internet
            return
        route.continue_()

    def wait_for_navigation(self, path: str, timeout_ms: int = 5000) -> None:
        """Wait until the page tried to go to ``path``."""
        for _attempt in range(timeout_ms // 20):
            if path in self.navigations:
                return
            self.page.wait_for_timeout(20)
        raise AssertionError(f"no navigation to {path!r}, only {self.navigations}")

    def login(self, user) -> None:
        client = Client()
        client.force_login(user)
        self.context.add_cookies(
            [{"name": settings.SESSION_COOKIE_NAME, "value": client.session.session_key, "url": self.base_url}]
        )

    def flash(self, text: str, extra_tags: str = "", level: int = messages.INFO) -> None:
        """Queue a Django message that the next page shows."""
        request = RequestFactory().get("/")
        storage = CookieStorage(request)
        storage.add(level, text, extra_tags)
        response = HttpResponse()
        storage.update(response)
        cookie = response.cookies[CookieStorage.cookie_name]
        self.context.add_cookies([{"name": CookieStorage.cookie_name, "value": cookie.value, "url": self.base_url}])

    def consent(self, consent: dict[str, bool] | None = None) -> None:
        """Store a cookie consent before any script of the next pages runs."""
        value = json.dumps(json.dumps(ALL_CONSENT if consent is None else consent))
        self.context.add_init_script(f"if (!sessionStorage.length) localStorage.setItem('cookieConsent', {value});")

    def prepare(self) -> Page:
        """A new page with coverage running, so that routes and fakes can be installed before ``open``."""
        self.collect()
        if self.page:
            self.page.close()
        self.page = self.context.new_page()
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self._scripts = {}
        self._templates = set()
        self._cdp = self.context.new_cdp_session(self.page)
        self._cdp.on("Debugger.scriptParsed", self._script_parsed)
        self._cdp.send("Debugger.enable")
        self._cdp.send("Profiler.enable")
        self._cdp.send("Profiler.startPreciseCoverage", {"callCount": True, "detailed": True})
        return self.page

    def open(self, path: str, page: Page | None = None) -> Page:
        page = page or self.prepare()
        self._allowed_document = urldefrag(self.base_url + path).url  # requests carry no fragment
        page.goto(path)
        return page

    def open_template(
        self, name: str, context: dict | None = None, path: str = "page", content_type: str = "text/html"
    ) -> Page:
        """Show a rendered template that has no address of its own (error pages)."""
        page = self.prepare()
        url = f"{TEMPLATE_PATH}{path}"
        self._documents[self.base_url + url] = (render_to_string(name, context), content_type)
        return self.open(url, page)

    def serve(self, path: str, body: str, content_type: str = "text/html") -> None:
        self._documents[self.base_url + path] = (body, content_type)

    def open_secure(self, body: str) -> Page:
        """Show ``body`` on an HTTPS origin (the live server only speaks HTTP)."""
        url = f"{SECURE_ORIGIN}/page"
        self._documents[url] = (body, "text/html")
        page = self.prepare()
        self._allowed_document = url
        page.goto(url)
        return page

    def _script_parsed(self, event: dict) -> None:
        if event["url"].startswith((self.base_url, SECURE_ORIGIN)):
            self._scripts[event["scriptId"]] = event["url"]

    def collect(self) -> None:
        """Save the coverage of the current page (needed before it is closed or left)."""
        if self.page is None or self.page.is_closed():
            return
        executed = []
        for script in self._cdp.send("Profiler.takePreciseCoverage")["result"]:
            url = self._scripts.get(script["scriptId"])
            if url is None:
                continue
            path = urlsplit(url).path
            if path.startswith("/static/") and not path.startswith(STATIC_PREFIXES):
                continue  # third-party libraries
            name = path.rsplit("/", 1)[1] if path.startswith(STATIC_PREFIXES) else None
            if name in coverage.THIRD_PARTY:
                continue
            try:
                source = self._cdp.send("Debugger.getScriptSource", {"scriptId": script["scriptId"]})["scriptSource"]
            except Error:  # already discarded by the browser; its lines then simply count as not covered
                continue
            executed.append((name, source, script["functions"]))
        coverage.record(executed, sorted(self._templates))

    def close(self) -> None:
        self.collect()
        template_rendered.disconnect(self._template_rendered)
        self.context.close()
