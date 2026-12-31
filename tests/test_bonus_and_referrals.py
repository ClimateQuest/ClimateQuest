import datetime
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.html import escapejs

from aktionen.models import Aktion, BonusEvent
from home.models import Benachrichtigung
from personals.referrals import (
    REFERRAL_BONUS_KLIMAPUNKTE,
    REFERRAL_QUERY_PARAMETER,
    REFERRAL_SESSION_KEY,
    referral_code,
    referral_path,
    referrer_from_code,
)
from tests.test_aktionen import form
from tests.test_personals import register_data, social_apps  # noqa: F401 - social_apps is an autouse fixture
from utils.functions import get_all_klimapunkte_from_user, get_klimapunkte_by_user

pytestmark = pytest.mark.usefixtures("no_push")


@pytest.fixture
def recaptcha_ok():
    with mock.patch("personals.views.recaptcha_passed", return_value=True):
        yield


def make_event(hours_from=-1, hours_to=1, **kwargs):
    now = timezone.now()
    return BonusEvent.objects.create(
        name=kwargs.pop("name", "Weihnachtsaktion"),
        start=now + datetime.timedelta(hours=hours_from),
        end=now + datetime.timedelta(hours=hours_to),
        **kwargs,
    )


# ---- bonus events ----------------------------------------------------------------------------------


def test_no_event_means_factor_one(db):
    assert BonusEvent.current() is None
    assert BonusEvent.current_multiplier() == 1.0


def test_running_event_doubles_new_actions(user, action_type, make_aktion):
    make_event()
    aktion = make_aktion(user, action_type, quantity=2.5)  # 2.5 * 2.0 = 5 points
    assert aktion.multiplier == 2.0
    assert aktion.impact == 10
    assert get_all_klimapunkte_from_user(user) == 10
    assert get_klimapunkte_by_user([user.id])[user.id] == 10


def test_expired_and_future_events_do_not_count(user, action_type, make_aktion):
    make_event(hours_from=-5, hours_to=-1)
    make_event(hours_from=1, hours_to=5)
    assert make_aktion(user, action_type).multiplier == 1.0


def test_event_end_is_exclusive(db):
    event = make_event()
    assert BonusEvent.current(event.end) is None
    assert BonusEvent.current(event.start) == event


def test_overlapping_events_use_the_highest_factor(db):
    make_event(multiplier=2)
    make_event(multiplier=3, name="Mega")
    assert BonusEvent.current_multiplier() == 3


def test_points_stay_after_the_event_ended(user, action_type, make_aktion):
    event = make_event()
    aktion = make_aktion(user, action_type)
    BonusEvent.objects.filter(pk=event.pk).update(end=timezone.now() - datetime.timedelta(minutes=1))
    aktion.refresh_from_db()
    assert aktion.impact == 4
    assert make_aktion(user, action_type).multiplier == 1.0


def test_editing_an_action_keeps_its_factor(user, action_type, make_aktion):
    event = make_event()
    aktion = make_aktion(user, action_type)
    event.delete()
    aktion.quantity = 3
    aktion.save()
    assert Aktion.objects.get(pk=aktion.pk).impact == 3 * 2 * 2


def test_creating_an_action_directly_stores_the_factor(user, action_type):
    make_event()
    aktion = Aktion(user=user, aktion=action_type, quantity=1)
    aktion.save(force_insert=True)
    assert Aktion.objects.get(pk=aktion.pk).multiplier == 2.0


def test_event_clean_rejects_end_before_start():
    now = timezone.now()
    with pytest.raises(ValidationError):
        BonusEvent(name="x", start=now, end=now - datetime.timedelta(hours=1)).clean()
    BonusEvent(name="x", start=now, end=now + datetime.timedelta(hours=1)).clean()


def test_event_str(db):
    assert str(make_event()) == "Weihnachtsaktion (x2)"


def test_add_view_awards_the_bonus_and_shows_the_banner(logged_in, user, action_type):
    make_event()
    assert "Weihnachtsaktion" in logged_in.get("/aktionen/add/").content.decode()
    response = logged_in.post("/aktionen/add/", form(action_type))
    aktion = Aktion.objects.get(user=user)
    assert aktion.multiplier == 2.0
    assert response.url.startswith("/")
    assert "Bonus-Event" in logged_in.get(response.url).content.decode()


def test_add_view_without_event_has_no_banner(logged_in, action_type):
    assert "bonus-event-banner" not in logged_in.get("/aktionen/add/").content.decode()


def test_dashboard_shows_banner_and_invite_link(logged_in, user, levels):
    make_event()
    response = logged_in.get("/dashboard/")
    html = response.content.decode()
    assert "bonus-event-banner" in html
    # The link is only handed to the share button's script, escaped for JavaScript.
    invite_url = response.context["invite_url"]
    assert f"shareDifferentLink('{escapejs(invite_url)}')" in html
    # The code is timestamped, so compare whom the link invites instead of the link itself.
    query = parse_qs(urlsplit(invite_url).query)
    assert referrer_from_code(query[REFERRAL_QUERY_PARAMETER][0]) == user


def test_admin_can_create_events(client, staff):
    client.force_login(staff)
    staff.is_superuser = True
    staff.save()
    assert client.get("/ClimateQuestAdmin/aktionen/bonusevent/add/").status_code == 200


# ---- invitations -----------------------------------------------------------------------------------


def test_referral_code_round_trip(user):
    assert referrer_from_code(referral_code(user)) == user
    assert referrer_from_code("forged") is None
    assert referrer_from_code(referral_code(user)[:-2] + "xx") is None


def test_referral_code_of_deleted_user(make_user):
    gone = make_user()
    code = referral_code(gone)
    gone.delete()
    assert referrer_from_code(code) is None


def test_register_via_invitation_rewards_the_inviter(client, user, worldwide, recaptcha_ok):
    client.get(referral_path(user))
    assert referrer_from_code(client.session[REFERRAL_SESSION_KEY]) == user
    client.post("/personals/register/", register_data())
    newbie = User.objects.get(username="newbie")
    user.usererweitert.refresh_from_db()
    assert user.usererweitert.additional_klimapunkte == REFERRAL_BONUS_KLIMAPUNKTE
    assert get_all_klimapunkte_from_user(user) == REFERRAL_BONUS_KLIMAPUNKTE
    assert newbie.usererweitert.referred_by == user
    assert Benachrichtigung.objects.filter(user=user).exists()
    assert REFERRAL_SESSION_KEY not in client.session


def test_invitation_bonus_is_not_multiplied_by_events(client, user, worldwide, recaptcha_ok):
    make_event()
    client.get(referral_path(user))
    client.post("/personals/register/", register_data())
    assert get_all_klimapunkte_from_user(User.objects.get(pk=user.pk)) == REFERRAL_BONUS_KLIMAPUNKTE


def test_register_without_invitation_gives_nothing(client, user, worldwide, recaptcha_ok):
    client.post("/personals/register/", register_data())
    assert get_all_klimapunkte_from_user(User.objects.get(pk=user.pk)) == 0
    assert User.objects.get(username="newbie").usererweitert.referred_by is None


def test_forged_invitation_is_ignored(client, user, worldwide, recaptcha_ok):
    client.get("/personals/register/?ref=forged")
    assert REFERRAL_SESSION_KEY not in client.session
    client.post("/personals/register/", register_data())
    assert get_all_klimapunkte_from_user(user) == 0


def test_failed_registration_keeps_the_invitation(client, user, worldwide, recaptcha_ok):
    client.get(referral_path(user))
    client.post("/personals/register/", register_data(username=""))
    assert referrer_from_code(client.session[REFERRAL_SESSION_KEY]) == user


def test_deleted_inviter_between_visit_and_registration(client, make_user, worldwide, recaptcha_ok):
    inviter = make_user()
    client.get(referral_path(inviter))
    inviter.delete()
    assert client.post("/personals/register/", register_data()).url == "/dashboard/"
    assert User.objects.get(username="newbie").usererweitert.referred_by is None


def test_reward_without_session_is_a_noop(user):
    from personals.referrals import reward_referrer

    reward_referrer(object(), user)
    assert get_all_klimapunkte_from_user(user) == 0


def test_user_cannot_invite_themselves(client, user, rf):
    from personals.referrals import reward_referrer

    request = rf.get("/")
    request.session = {REFERRAL_SESSION_KEY: referral_code(user)}
    reward_referrer(request, user)
    user.usererweitert.refresh_from_db()
    assert user.usererweitert.additional_klimapunkte == 0
    assert user.usererweitert.referred_by is None


def test_non_integer_payload_is_rejected():
    from django.core import signing

    from personals.referrals import _SALT

    assert referrer_from_code(signing.dumps("abc", salt=_SALT)) is None


# ---- dashboard countdown ---------------------------------------------------------------------------


def test_dashboard_countdown_shows_the_text_of_the_active_language(client, en_client, user, levels):
    make_event(text_de="Wegen Weihnachten zählt alles doppelt.", text_en="Due to Christmas, everything counts twice.")
    for c, expected in ((client, "Wegen Weihnachten"), (en_client, "Due to Christmas")):
        c.force_login(user)
        html = c.get("/dashboard/").content.decode()
        assert 'id="bonus-event-countdown"' in html
        assert expected in html
        assert "data-end=" in html


def test_dashboard_without_event_has_no_countdown(logged_in, levels):
    assert "bonus-event-countdown" not in logged_in.get("/dashboard/").content.decode()
