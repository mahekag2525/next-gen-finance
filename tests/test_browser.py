"""Clicks through the site like a student would, in a real browser.

These get skipped if Playwright isn't installed. See the README for how to turn them on.
"""

import os
from threading import Thread

import pytest
from werkzeug.serving import make_server

from app import app

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect


@pytest.fixture(scope="module")
def address():
    server = make_server("127.0.0.1", 0, app, threaded=True)
    Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as playwright:
        # CHROME lets you use a browser you already have
        chrome = playwright.chromium.launch(executable_path=os.environ.get("CHROME"))
        yield chrome
        chrome.close()


@pytest.fixture
def page(browser, address):
    tab = browser.new_page(viewport={"width": 1240, "height": 900})
    problems = []
    tab.on("pageerror", lambda error: problems.append(str(error)))
    tab.on("dialog", lambda dialog: (problems.append("a pop-up opened"), dialog.dismiss()))
    tab.goto(address)
    expect(tab.locator("#headline")).to_contain_text("debt-free")
    yield tab
    tab.close()
    assert problems == []


def ticket(page, number):
    return page.locator(".ticket").nth(number)


def test_it_says_who_wins_and_why(page):
    expect(page.locator("#headline")).to_contain_text("Chicago gets you debt-free")
    expect(page.locator("#why li").first).to_contain_text("more a month than Bengaluru")
    expect(ticket(page, 0).locator(".stamp")).to_be_visible()
    expect(ticket(page, 1).locator(".stamp")).to_be_hidden()


def test_the_1000_futures_follow_your_choices(page):
    chance = page.locator(".percent-big b").first
    before = chance.inner_text()
    page.locator("[name=level_0]").select_option("4")
    expect(chance).not_to_have_text(before)
    expect(page.locator("#chances canvas")).to_have_count(2)
    expect(page.locator(".cases").first).to_contain_text("In the middle")
    expect(page.locator(".cases").first.locator("dd")).to_have_count(3)
    page.locator("[name=visa]").select_option("resident")
    expect(page.locator("[name=level_0]")).to_be_hidden()
    page.locator("[data-loan=borrowed]").fill("0")
    expect(page.locator("#futures")).to_be_hidden()


def test_a_roommate_gets_you_there_sooner(page):
    date = ticket(page, 0).locator(".date")
    before = date.inner_text()
    ticket(page, 0).get_by_label("with a roommate").check()
    expect(date).not_to_have_text(before)
    expect(ticket(page, 0).locator("[data-cost=rent]")).to_have_value("1068")
    ticket(page, 0).get_by_label("with family").check()
    expect(ticket(page, 0).locator("[data-cost=rent]")).to_have_value("0")


def test_add_and_remove_a_third_job(page):
    page.locator("#add-job").click()
    expect(page.locator(".ticket")).to_have_count(3)
    expect(ticket(page, 2).locator(".date")).not_to_be_empty()
    page.get_by_role("button", name="Remove job C").click()
    expect(page.locator(".ticket")).to_have_count(2)


def test_it_warns_you_when_the_pay_does_not_cover_the_bills(page):
    ticket(page, 0).locator("[data-job=salary]").fill("30000")
    expect(ticket(page, 0).locator(".warn")).to_contain_text("run short")


def test_an_empty_box_gives_a_clear_message_and_you_can_recover(page):
    loan = page.locator("[data-loan=borrowed]")
    loan.fill("")
    expect(page.locator("#error")).to_contain_text("needs a number")
    loan.fill("3000000")
    expect(page.locator("#error")).to_be_hidden()


def test_losing_the_internet_gives_a_message(page):
    page.route("**/api/compare", lambda route: route.abort())
    ticket(page, 0).locator("[data-job=salary]").fill("95000")
    expect(page.locator("#error")).to_contain_text("Check your internet")


def test_code_typed_into_a_box_stays_text(page):
    ticket(page, 1).locator("[data-job=country]").select_option("other")
    ticket(page, 1).locator("[data-job=name]").fill("<img src=x onerror=alert(1)>")
    for name in ["rent", "food", "transport", "health", "other"]:
        ticket(page, 1).locator(f"[data-cost={name}]").fill("20000")
    expect(page.locator("#headline")).to_contain_text("<img src=x")
    assert page.locator("img").count() == 0


def test_download(page):
    with page.expect_download() as download:
        page.locator("#download").click()
    assert download.value.suggested_filename == "my-debt-free-plan.pdf"


@pytest.mark.parametrize("width", [320, 390, 820, 1240])
def test_nothing_sticks_out_sideways(page, width):
    page.set_viewport_size({"width": width, "height": 800})
    page.locator("#add-job").click()
    expect(ticket(page, 2).locator(".date")).not_to_be_empty()
    assert page.evaluate("document.documentElement.scrollWidth") <= width


def test_the_answer_follows_you_on_a_phone(page):
    page.set_viewport_size({"width": 390, "height": 800})
    page.evaluate("scrollTo(0, 0)")
    expect(page.locator("#peek")).to_contain_text("Chicago is fastest")
    page.locator("#peek").click()
    expect(page.locator("#headline")).to_be_in_viewport()
    expect(page.locator("#peek")).to_be_hidden()


def test_works_with_only_the_keyboard(page):
    slider = page.locator("[name=late_months]")
    slider.focus()
    page.keyboard.press("ArrowRight")
    expect(ticket(page, 0).locator(".change")).to_contain_text("later than your plan")


def test_a_degree_that_is_not_stem_gives_you_one_try(page):
    expect(page.locator("#futures-note")).to_contain_text("3 tries")
    page.locator("[name=stem]").select_option("no")
    expect(page.locator("#futures-note")).to_contain_text("1 try")


def test_only_us_jobs_ask_for_a_lottery_level(page):
    expect(page.locator("[name=level_0]")).to_be_visible()
    expect(page.locator("[name=level_1]")).to_be_hidden()
    ticket(page, 1).locator("[data-job=country]").select_option("US")
    expect(page.locator("[name=level_1]")).to_be_visible()


def set_slider(page, name, value):
    page.locator(f"[name={name}]").evaluate(
        "(slider, value) => { slider.value = value; slider.dispatchEvent(new Event('input', {bubbles: true})) }", value)


def test_removing_a_job_keeps_the_other_answers_with_their_job(page):
    page.locator("#add-job").click()
    set_slider(page, "rating_1_family", 5)  # Bengaluru
    set_slider(page, "rating_2_family", 1)  # London
    page.locator("[name=level_0]").select_option("4")  # Chicago
    page.locator("[name=leave_to]").select_option(label="London")
    page.get_by_role("button", name="Remove job A").click()
    expect(page.locator(".ticket")).to_have_count(2)
    expect(page.locator("[name=rating_0_family]")).to_have_value("5")
    expect(page.locator("[name=rating_1_family]")).to_have_value("1")
    expect(page.locator("[name=level_0]")).to_have_value("1")
    assert page.locator("[name=leave_to] option:checked").inner_text() == "London"


def test_with_no_offers_it_says_what_you_would_need(page):
    for i in (0, 1):
        ticket(page, i).locator("[data-job=no_offer]").check()
    expect(page.locator("#headline")).to_contain_text("you'd need $")
    expect(page.locator("#headline")).to_contain_text("in Bengaluru")
