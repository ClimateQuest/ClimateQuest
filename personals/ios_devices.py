"""Proof for the iOS app that a push token may be registered for a user.

The page sends a signed token to the app right after login (``templates/base.html``, message "logged-in"); the app
sends it back with its APNs token. Without it anybody could register a device for any user id and receive that
user's push messages. The token names the user, expires and becomes invalid when the password changes.
"""

from __future__ import annotations

from datetime import timedelta

from django.contrib.auth.models import User
from django.core import signing
from django.utils.crypto import constant_time_compare

REGISTRATION_SALT = "personals.ios-device-registration"
REGISTRATION_MAX_AGE = timedelta(days=30)  # the app may get its APNs token long after the login


def _password_fingerprint(user: User) -> str:
    return user.get_session_auth_hash()[:16]


def registration_token(user: User) -> str:
    """Signed, time-stamped token that allows registering a device for ``user``."""
    return signing.dumps({"user": user.pk, "password": _password_fingerprint(user)}, salt=REGISTRATION_SALT)


def user_for_registration_token(token: object) -> User | None:
    """The active user the token was issued to, or None if it is missing, forged, expired or outdated."""
    if not isinstance(token, str) or not token:
        return None
    try:
        payload = signing.loads(token, salt=REGISTRATION_SALT, max_age=REGISTRATION_MAX_AGE)
    except signing.BadSignature:  # includes SignatureExpired
        return None
    user = User.objects.filter(pk=payload.get("user"), is_active=True).first()
    if user is None or not constant_time_compare(payload.get("password", ""), _password_fingerprint(user)):
        return None
    return user
