"""Weekly evaluation of the hall of fame challenges (run by a cron job, see ``CRONJOBS`` in the settings)."""

from collections.abc import Callable
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.db.models import F, Q, QuerySet, Sum, Window
from django.db.models.functions import Rank
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import Promise
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from core.i18n import LocalizedText, assign_translations, localized_short_date
from family.models import Family
from hall_of_fame.models import HallOfFameData, HallOfFameEntry
from utils.functions import WORLDWIDE_RANKING_NAME, create_notification

MIN_WEEKLY_KLIMAPUNKTE = 50
MIN_WEEKLY_BIKE_KILOMETERS = 50
TOP_RANK_LIMIT = 5
# Primary keys of the predefined actions in the production database.
BIKE_ACTION_ID = 19
VEGAN_ACTION_ID = 20
VEGETARIAN_ACTION_IDS = [VEGAN_ACTION_ID, 22]


def _qualified_users_50_points(week_start: date, today: date) -> QuerySet[User]:
    return User.objects.annotate(
        weekly_klimapunkte=Sum(
            F("aktion__aktion__klimapunkte") * F("aktion__quantity") * F("aktion__multiplier"),
            filter=Q(aktion__date__gte=week_start),
        )
    ).filter(weekly_klimapunkte__gte=MIN_WEEKLY_KLIMAPUNKTE)


def _qualified_users_top_5(week_start: date, today: date) -> QuerySet[User]:
    family = Family.objects.get(name=WORLDWIDE_RANKING_NAME)
    return (
        family.members.filter(aktion__date__gte=week_start)
        .annotate(
            total_klimapunkte=Sum(F("aktion__aktion__klimapunkte") * F("aktion__quantity") * F("aktion__multiplier")),
            rank=Window(expression=Rank(), order_by=F("total_klimapunkte").desc()),
        )
        .filter(rank__lte=TOP_RANK_LIMIT)
    )


def _qualified_users_bike(week_start: date, today: date) -> QuerySet[User]:
    return User.objects.annotate(
        weekly_kilometers_by_bike=Sum(
            F("aktion__quantity"), filter=Q(aktion__date__gte=week_start) & Q(aktion__aktion__id=BIKE_ACTION_ID)
        )
    ).filter(weekly_kilometers_by_bike__gte=MIN_WEEKLY_BIKE_KILOMETERS)


def _qualified_users_vegetarian(week_start: date, today: date) -> QuerySet[User]:
    return User.objects.filter(
        aktion__aktion_id__in=VEGETARIAN_ACTION_IDS, aktion__date=today, aktion__quantity__gte=1
    ).distinct()


def _qualified_users_vegan(week_start: date, today: date) -> QuerySet[User]:
    return User.objects.filter(
        aktion__aktion_id=VEGAN_ACTION_ID, aktion__date=today, aktion__quantity__gte=1
    ).distinct()


def _qualified_users_article(week_start: date, today: date) -> QuerySet[User]:
    return User.objects.filter(artikel__created_at__range=(week_start, today)).distinct()


def _qualified_users_event(week_start: date, today: date) -> QuerySet[User]:
    return User.objects.filter(event__created_at__range=(week_start, today)).distinct()


def _qualified_users_petition(week_start: date, today: date) -> QuerySet[User]:
    return User.objects.filter(created_petitions__created_at__range=(week_start, today)).distinct()


# Description of the achievement with {start} and {end} placeholders.
DESCRIPTIONS = {
    _qualified_users_50_points: _("Hat zwischen dem {start} und dem {end} 50 oder mehr Klimapunkte gesammelt."),
    _qualified_users_top_5: _("War zwischen dem {start} und dem {end} einer der Top-5 Klimapunkt-Sammler."),
    _qualified_users_bike: _("Ist zwischen dem {start} und dem {end} mindestens 50 Kilometer Fahrrad gefahren."),
    _qualified_users_vegetarian: _("Hat sich zwischen dem {start} und dem {end} vegetarisch ernährt."),
    _qualified_users_vegan: _("Hat sich zwischen dem {start} und dem {end} vegan ernährt."),
    _qualified_users_article: _("Hat zwischen dem {start} und dem {end} einen Artikel veröffentlicht."),
    _qualified_users_event: _("Hat zwischen dem {start} und dem {end} ein Event veröffentlicht."),
    _qualified_users_petition: _("Hat zwischen dem {start} und dem {end} eine Petition erstellt."),
}

# (evaluation of the finished week, number of the following step, next week's challenge)
WEEKLY_STEPS: list[tuple[Callable[[date, date], QuerySet[User]], int, Promise]] = [
    (_qualified_users_50_points, 1, _("Sei in der nächsten Woche einer der Top-5 Klimapunkte-Sammler")),
    (_qualified_users_top_5, 2, _("Fahre nächste Woche mindestens 50 Kilometer mit dem Fahrrad")),
    (_qualified_users_bike, 3, _("Ernähre dich nächste Woche vegetarisch")),
    (_qualified_users_vegetarian, 4, _("Ernähre dich nächste Woche vegan")),
    (_qualified_users_vegan, 5, _("Erstelle nächste Woche mindestens einen Artikel")),
    (_qualified_users_article, 6, _("Erstelle nächste Woche mindestens ein Event")),
    (_qualified_users_event, 7, _("Erstelle nächste Woche mindestens eine Petition")),
    (_qualified_users_petition, 0, _("Sammle nächste Woche mindestens 50 Klimapunkte")),
]
INDUCTED = _("Du wurdest in die Hall of Fame aufgenommen")
NEW_CHALLENGE = _("Es ist eine neue Challenge verfügbar, um nächste Woche in die Hall of Fame zu kommen: {challenge}")


def induct_into_hall_of_fame(request, users, description: LocalizedText) -> None:
    users = list(users)
    entries = [HallOfFameEntry(user=user) for user in users]
    for entry in entries:
        assign_translations(entry, "description", description)
    HallOfFameEntry.objects.bulk_create(entries)
    for user in users:
        create_notification(request, INDUCTED, user=user, url=reverse("hall_of_fame_detail"))


def run_weekly_hall_of_fame(today: date | None = None) -> None:
    """Evaluate this week's challenge, induct the winners and announce the next challenge to everybody."""
    today = today or timezone.localdate()
    week_start = today - timedelta(days=today.weekday())
    request = RequestFactory().get("/")

    data, _created = HallOfFameData.objects.get_or_create(id=1)
    if not 0 <= data.weeks_count < len(WEEKLY_STEPS):
        data.weeks_count = 0
        data.save()
        return

    evaluate, next_step, challenge = WEEKLY_STEPS[data.weeks_count]
    description = format_lazy(
        DESCRIPTIONS[evaluate], start=localized_short_date(week_start), end=localized_short_date(today)
    )
    induct_into_hall_of_fame(request, evaluate(week_start, today), description)

    data.weeks_count = next_step
    assign_translations(data, "to_do", challenge)
    data.save()
    announcement = format_lazy(NEW_CHALLENGE, challenge=challenge)
    for user in User.objects.select_related("usererweitert"):
        request.user = user
        create_notification(request, announcement, user=user, url=reverse("hall_of_fame_detail"))
