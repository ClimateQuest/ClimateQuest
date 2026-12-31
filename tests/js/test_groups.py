"""Families and communities: chats, rankings, name checks and password criteria."""

import datetime
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone
from playwright.sync_api import expect

from community.models import Community
from family.models import Family

pytestmark = pytest.mark.django_db(transaction=True)

GOLD, SILVER, BRONZE = "rgb(255, 215, 0)", "rgb(192, 192, 192)", "rgb(205, 127, 50)"


@pytest.fixture
def family(make_user, user):
    family = Family.objects.create(name="Fam", password="p", admin_password="a", chat=True)
    family.members.add(user, *(make_user() for _ in range(3)))
    return family


@pytest.fixture
def community(family):
    community = Community.objects.create(name="Comm", password="p", admin_password="a", chat=True)
    community.members.add(family)
    return community


@pytest.fixture
def paths(family, community):
    return {
        "family": f"/de/family/family/{family.id}/",
        "community": f"/de/community/community/{community.id}/{family.id}/",
    }


@pytest.mark.parametrize("group", ["family", "community"])
def test_chat_can_be_reloaded(member, paths, group):
    page = member.open(f"{paths[group]}chat/")
    page.locator("#refresh").dispatch_event("click")
    member.wait_for_navigation(f"{paths[group]}chat/")


@pytest.mark.parametrize("group", ["family", "community"])
def test_chat_without_message_list(member, paths, group):
    page = member.open(f"{paths[group]}chat/")
    page.evaluate("document.querySelector('[class$=-messages]').remove();")
    page.evaluate("document.dispatchEvent(new Event('DOMContentLoaded'))")


@pytest.mark.parametrize("group", ["family", "community"])
def test_ranking(member, user, paths, group, action_type, make_aktion):
    make_aktion(user, action_type, 30)
    page = member.open(paths[group])
    entries = page.locator("li:has([id^=rank_])")
    if group == "family":
        colors = entries.evaluate_all("items => items.map((item) => item.style.borderLeftColor)")
        assert colors == [GOLD, SILVER, BRONZE, ""]
    expect(page.locator("[id^=rank_]").first).to_have_text("1.")
    page.locator("#me").evaluate("me => { me.scrollIntoView = () => { window.scrolled = true; }; }")
    page.locator("#to-me").dispatch_event("click")
    assert page.evaluate("window.scrolled")


def test_community_ranking_medals(member, make_user, paths, community):
    for number in range(3):
        other = Family.objects.create(name=f"F{number}", password="p", admin_password="a")
        other.members.add(make_user())
        community.members.add(other)
    page = member.open(paths["community"])
    colors = page.locator("li:has([id^=rank_])").evaluate_all("items => items.map((i) => i.style.borderLeftColor)")
    assert colors == [GOLD, SILVER, BRONZE, ""]


def today_somewhere_else() -> str:
    """A time zone whose date differs from the UTC date right now."""
    return "Pacific/Kiritimati" if timezone.now().hour >= 10 else "Pacific/Pago_Pago"


@pytest.mark.parametrize("group", ["family", "community", "klimapunkte"])
def test_custom_period(make_site, user, paths, group):
    zone = today_somewhere_else()
    user.usererweitert.time_zone = zone
    user.usererweitert.save()
    today = datetime.datetime.now(ZoneInfo(zone)).date().isoformat()
    site = make_site(timezone_id=zone)
    site.consent()
    site.login(user)
    page = site.open(paths.get(group, f"/de/users/klimapunkte/{user.id}/"))
    for field in ["#start_date", "#end_date"]:
        expect(page.locator(field)).to_have_value(today)
        expect(page.locator(field)).to_have_attribute("max", today)
    hidden = page.locator("#hiddenDateDiv")
    page.locator("#zeitraum").select_option("Benutzerdefiniert")
    expect(hidden).to_be_visible()
    page.locator("#zeitraum").select_option(index=0)
    expect(hidden).to_be_hidden()


def test_choosing_the_family_of_a_community(member, user, family, community):
    second = Family.objects.create(name="Zweite", password="p", admin_password="a")
    second.members.add(user)
    community.members.add(second)
    page = member.open("/de/community/communities/")
    link = page.locator(f".community-detail-link[data-community-id='{community.id}']")
    page.locator(".family-select").select_option(str(second.id))
    expect(link).to_have_attribute("href", f"/community/community/{community.id}/{second.id}/")
    expect(link).not_to_have_class("community-detail-link disabled-link")
    # The placeholder option cannot be picked; a restored form can still leave the select without a value.
    page.locator(".family-select").evaluate(
        "select => { select.selectedIndex = -1; select.dispatchEvent(new Event('change')); }"
    )
    expect(link).to_have_attribute("href", "#")


# ---- name checks and password criteria -------------------------------------------------------------

FORMS = [
    ("/de/family/create_family/", "familyname", "familyname", "family_admin_password"),
    ("/de/family/family/{family}/edit/", "new_familyname", "familyname", "new_admin_password"),
    ("/de/community/create_community/", "communityname", "communityname", "community_admin_password"),
    ("/de/community/community/{community}/{family}/edit/", "new_communityname", "communityname", "new_admin_password"),
]


@pytest.mark.parametrize("path, field, kind, password", FORMS)
def test_name_is_checked_while_typing(member, family, community, path, field, kind, password):
    page = member.open(path.format(family=family.id, community=community.id))
    feedback = page.locator(f"#{kind}-feedback")
    page.evaluate("document.body.insertAdjacentHTML('beforeend', '<p id=\"register-error\">x</p>')")
    control = page.locator(f"#{field}")
    control.fill("Fam" if kind == "familyname" else "Comm")
    expect(feedback).to_have_css("color", "rgb(255, 0, 0)")
    control.fill("Frei")
    expect(feedback).to_have_css("color", "rgb(0, 128, 0)")
    control.fill("")
    expect(feedback).to_have_text("")
    page.evaluate("document.getElementById('register-error')?.remove()")
    control.fill("Frei")
    expect(feedback).to_have_css("color", "rgb(0, 128, 0)")


@pytest.mark.parametrize("path, field, kind, password", FORMS)
def test_password_criteria(member, family, community, path, field, kind, password):
    page = member.open(path.format(family=family.id, community=community.id))
    valid = page.locator(".criteria-list .success-message")
    for text, count in [("a", 1), ("Abcdefg1!", 5), ("", 0)]:
        page.locator(f"#{password}").evaluate(
            "(input, text) => { input.value = text; input.dispatchEvent(new Event('input')); }", text
        )
        expect(valid).to_have_count(count)


@pytest.mark.parametrize("chat", [True, False])
@pytest.mark.parametrize("group", ["family", "community"])
def test_chat_setting_is_shown(member, family, community, paths, group, chat):
    target = family if group == "family" else community
    target.chat = chat
    target.save()
    page = member.open(f"{paths[group]}edit/")
    expect(page.locator("#chat_checkbox")).to_be_checked(checked=chat)
