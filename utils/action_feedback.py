"""Notifications and flash messages after an action was created, edited or deleted."""

from django.contrib import messages
from django.urls import reverse
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from core.i18n import escaped_translation
from utils.functions import create_notification

PARTY = '<span class="emoji">&#x1F973;</span>'
SAD = '<span class="emoji">&#x1F622;</span>'

# The website asks for a review once, when this level is reached (the second level-up of a new user).
REVIEW_PROMPT_LEVEL = 2

# Message per verb. ``{name}`` is the action type, ``{level}`` the new level.
LEVEL_UP = {
    "created": _("Du hast eine neue Aktion vom Typen {name} erstellt und bist so ins Level {level} aufgestiegen."),
    "edited": _("Du hast eine Aktion vom Typen {name} bearbeitet und bist so ins Level {level} aufgestiegen."),
}
LEVEL_DOWN = {
    "edited": _(
        "Du hast eine Aktion vom Typen {name} bearbeitet, dadurch Klimapunkte verloren und bist so ins Level "
        "{level} abgestiegen."
    ),
    "deleted": _(
        "Du hast eine Aktion vom Typen {name} gelöscht, dadurch Klimapunkte verloren und bist so ins Level "
        "{level} abgestiegen."
    ),
}
STREAK_UP = {
    "created": _("Du hast eine neue Aktion vom Typen {name} erstellt und so deine Streak verlängert."),
    "edited": _("Du hast eine Aktion vom Typen {name} bearbeitet und so deine Streak verlängert."),
}
STREAK_DOWN = {
    "edited": _("Du hast eine Aktion vom Typen {name} bearbeitet und so deine Streak verkürzt."),
    "deleted": _("Du hast eine Aktion vom Typen {name} gelöscht und so deine Streak verkürzt."),
}


def _announce(request, template, emoji, level_url, flash, **values):
    """Notify the user (stored in every language) and flash the same text in the request's language."""
    text = format_lazy("{} {}", format_lazy(template, **values), emoji)
    create_notification(request, text, request.user, url=level_url)
    flash(request, str(text))


def request_review(request, level_number):
    """Ask for a review after a level-up: the apps are asked on every one, the website on reaching REVIEW_PROMPT_LEVEL.

    Decided on the server so that no counter has to be stored in the browser (§ 25 TDDDG).
    """
    extra_tags = "rating-prompt" if level_number == REVIEW_PROMPT_LEVEL else ""
    messages.info(request, "request-review", extra_tags=extra_tags)


def report_action_change(request, verb, action_type, old, new):
    """Notify the user about level and streak changes caused by creating/editing/deleting an action.

    ``old`` and ``new`` are ``(level_info, streak)`` tuples taken before and after the change.
    """
    (old_level, old_streak), (new_level, new_streak) = old, new
    name = escaped_translation(action_type, "name")
    current = new_level["current_level"]

    if current is not None:
        level = escaped_translation(current, "description")
        if old_level["level_number"] < new_level["level_number"] and verb in LEVEL_UP:
            _announce(request, LEVEL_UP[verb], PARTY, reverse("level_me"), messages.success, name=name, level=level)
            if verb == "created":
                request_review(request, new_level["level_number"])
        elif old_level["level_number"] > new_level["level_number"] and verb in LEVEL_DOWN:
            _announce(request, LEVEL_DOWN[verb], SAD, reverse("level_me"), messages.error, name=name, level=level)

    if old_streak < new_streak and verb in STREAK_UP:
        _announce(request, STREAK_UP[verb], PARTY, reverse("dashboard"), messages.success, name=name)
    elif old_streak > new_streak and verb in STREAK_DOWN:
        _announce(request, STREAK_DOWN[verb], SAD, reverse("dashboard"), messages.error, name=name)
