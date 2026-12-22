"""Invitation links: a user who invites a friend receives climate points once the friend has registered."""

from django.contrib.auth.models import User
from django.core import signing
from django.db.models import F
from django.urls import reverse
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from utils.functions import create_notification

from .models import UserErweitert

REFERRAL_BONUS_KLIMAPUNKTE = 5
REFERRAL_QUERY_PARAMETER = "ref"
REFERRAL_SESSION_KEY = "referral_code"
_SALT = "climatequest.referral"

REFERRAL_NOTIFICATION = _("Dein Freund hat sich bei ClimateQuest registriert. Dafür erhältst du {points} Klimapunkte!")


def referral_code(user):
    """Signed, unguessable code of the invitation link of ``user``."""
    return signing.dumps(user.pk, salt=_SALT, compress=True)


def referrer_from_code(code):
    """The user an invitation code belongs to, or None for a missing, forged or outdated code."""
    try:
        user_id = signing.loads(code, salt=_SALT)
    except signing.BadSignature:
        return None
    return User.objects.filter(pk=user_id).first() if isinstance(user_id, int) else None


def referral_path(user):
    return f"{reverse('register_view')}?{REFERRAL_QUERY_PARAMETER}={referral_code(user)}"


def remember_referral(request):
    """Store a valid invitation code of the registration link in the session (it survives sign-up with Google/Apple)."""
    code = request.GET.get(REFERRAL_QUERY_PARAMETER)
    if code and referrer_from_code(code) is not None:
        request.session[REFERRAL_SESSION_KEY] = code


def reward_referrer(request, user):
    """Called for every new user: credit the inviter stored in the session (once, and never the user itself)."""
    session = getattr(request, "session", None)
    code = session.pop(REFERRAL_SESSION_KEY, None) if session is not None else None
    referrer = referrer_from_code(code) if code else None
    if referrer is None or referrer.pk == user.pk:
        return
    UserErweitert.objects.filter(user=user).update(referred_by=referrer)
    UserErweitert.objects.filter(user=referrer).update(
        additional_klimapunkte=F("additional_klimapunkte") + REFERRAL_BONUS_KLIMAPUNKTE
    )
    create_notification(
        request,
        format_lazy(REFERRAL_NOTIFICATION, points=REFERRAL_BONUS_KLIMAPUNKTE),
        user=referrer,
        url=reverse("klimapunkte_me"),
    )
