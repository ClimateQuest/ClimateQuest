"""One request at a time for the live server of the browser tests."""

import threading

_lock = threading.Lock()


class OneRequestAtATime:
    """The live server threads share the connection of the in-memory SQLite test database."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        with _lock:
            return self.get_response(request)
