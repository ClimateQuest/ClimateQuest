def test_smoke(member):
    page = member.open("/de/dashboard/")
    page.wait_for_load_state("load")
    assert page.locator("#header").is_visible()
