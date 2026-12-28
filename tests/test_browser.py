"""Clicks through the site like a student would, in a real browser.

These get skipped if Playwright isn't installed. See the README for how to turn them on.
"""

import os
import re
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
    expect(page.locator(".cases").first.locator("dt")).to_have_count(3)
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
    expect(page.locator("#error")).to_contain_text("is empty")
    expect(loan).to_have_attribute("aria-invalid", "true")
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


def test_a_saved_plan_comes_back(page):
    page.locator("#add-job").click()
    ticket(page, 0).locator("[data-job=salary]").fill("101000")
    ticket(page, 0).get_by_label("with a roommate").check()
    ticket(page, 1).locator("[data-cost=rent]").evaluate("(box) => { box.closest('details').open = true }")
    ticket(page, 1).locator("[data-cost=food]").fill("12345")
    page.locator("[name=stem]").select_option("no")
    set_slider(page, "rating_2_family", 5)
    page.locator("#summary select").select_option("IN")
    expect(ticket(page, 0).locator("dd").first).to_contain_text("₹")
    page.locator("#save").click()
    expect(page.locator("#save-note")).to_have_text("Saved.")
    dates = page.locator(".ticket .date").all_inner_texts()

    page.reload()
    expect(page.locator(".ticket .date")).to_have_text(dates)
    expect(ticket(page, 0).locator("[data-job=salary]")).to_have_value("101000")
    expect(ticket(page, 0).get_by_label("with a roommate")).to_be_checked()
    expect(ticket(page, 1).locator("[data-cost=food]")).to_have_value("12345")
    expect(page.locator("[name=stem]")).to_have_value("no")
    expect(page.locator("[name=rating_2_family]")).to_have_value("5")
    expect(ticket(page, 0).locator("dd").first).to_contain_text("₹")

    page.locator("#forget").click()
    page.reload()
    expect(page.locator(".ticket")).to_have_count(2)
    expect(ticket(page, 0).locator("[data-job=salary]")).to_have_value("90000")


def test_a_broken_saved_plan_does_not_break_the_page(page):
    page.evaluate("localStorage.setItem('my-plan', '{\"loans\": 1}')")
    page.reload()
    expect(page.locator(".ticket")).to_have_count(2)
    expect(page.locator(".loan")).to_have_count(1)
    expect(page.locator("#headline")).to_contain_text("Chicago gets you debt-free")


def test_money_sent_home_slows_you_down_and_shows_up(page):
    expect(page.locator("#months")).not_to_contain_text("Sent home")
    box = ticket(page, 0).locator("[data-cost=sent_home]")
    box.evaluate("(box) => { box.closest('details').open = true }")
    before = ticket(page, 0).locator(".date").inner_text()
    box.fill("300")
    expect(ticket(page, 0).locator(".date")).not_to_have_text(before)
    expect(page.locator("#months")).to_contain_text("Sent home")
    expect(page.locator("#why")).to_contain_text("send home $300 a month from Chicago")


def test_the_quick_questions_fill_in_the_page(page):
    page.locator("#quick-start").click()
    quick = page.locator("#quick")
    press = lambda name: quick.get_by_role("button", name=name, exact=True).click()
    press("Next")
    expect(quick).to_contain_text("A rough guess is fine")
    quick.get_by_label("Amount").fill("4000000")
    press("Next")
    press("Not sure, use 10%")
    press("2029")
    press("Next")
    quick.get_by_label("Pay a year").fill("85000")
    page.keyboard.press("Enter")
    quick.get_by_label("Country").select_option("GB")
    press("Next")
    press("Not sure, use £38,000")
    press("Back")
    quick.get_by_label("Pay a year").fill("40000")
    press("Next")
    press("A roommate")
    press("A student from India")
    press("Yes")
    expect(quick.locator("h2")).to_contain_text("debt-free")
    expect(quick.locator(".quick-dates li")).to_have_count(2)
    press("See the full plan")
    expect(quick).to_be_hidden()
    expect(page.locator("#headline")).to_be_in_viewport()
    expect(page.locator("[data-loan=borrowed]")).to_have_value("4000000")
    expect(ticket(page, 0).locator("[data-job=salary]")).to_have_value("85000")
    expect(ticket(page, 1).locator("[data-job=salary]")).to_have_value("40000")
    expect(ticket(page, 1).get_by_label("with a roommate")).to_be_checked()


def test_the_quick_questions_skip_what_you_do_not_need(page):
    page.goto(page.url + "#quick")
    page.reload()
    quick = page.locator("#quick")
    press = lambda name: quick.get_by_role("button", name=name, exact=True).click()
    press("I don't have a loan")
    press("2029")
    quick.get_by_label("Country").select_option("IN")
    press("Next")
    quick.get_by_role("button", name="Not sure").click()
    press("Just the one place")
    press("Family")
    expect(quick.locator("h2")).to_contain_text("after 5 years")


def test_closing_the_quick_questions_changes_nothing(page):
    page.locator("#quick-start").click()
    page.locator("#quick").get_by_label("Amount").fill("1")
    page.keyboard.press("Escape")
    expect(page.locator("#quick")).to_be_hidden()
    expect(page.locator("[data-loan=borrowed]")).to_have_value("5000000")


def test_words_explain_themselves(page):
    tip = page.locator("#tip")
    word = page.locator(".term", has_text="Interest").first
    word.hover()
    expect(tip).to_have_text("What the bank charges you for the loan every year.")
    page.mouse.move(0, 0)
    expect(tip).to_be_hidden()
    word.click()
    expect(tip).to_be_visible()
    expect(page.locator("[data-loan=rate_pct]")).not_to_be_focused()
    page.keyboard.press("Escape")
    expect(tip).to_be_hidden()
    for one in page.locator(".term:visible").all():
        one.focus()
        assert len(tip.inner_text().split()) <= 20


def test_you_can_slide_across_the_chart(page):
    now = page.locator("#chart-now")
    expect(now).to_contain_text("2034")
    expect(now).to_contain_text("If you leave: $30.3k saved")
    before = now.inner_text()
    page.locator("#chart svg").hover(position={"x": 90, "y": 100})
    expect(now).to_contain_text("2029")
    expect(now).to_contain_text("in debt")
    assert now.inner_text() != before
    page.locator("#chart svg").focus()
    page.keyboard.press("ArrowRight")
    expect(now).to_contain_text("2030")


def test_the_main_facts_come_first(page):
    facts = page.locator("#facts")
    expect(facts.locator("div")).to_have_count(4)
    expect(facts).to_contain_text(ticket(page, 0).locator(".date").inner_text())
    expect(facts).to_contain_text("Not counting layoffs or refused visas")
    expect(facts).to_contain_text("If you have to leave")
    page.locator("[name=leave]").uncheck()
    expect(facts.locator("div")).to_have_count(3)
    page.locator("[data-loan=borrowed]").fill("0")
    expect(facts).to_contain_text("Saved after 5 years")
    expect(facts.locator("div")).to_have_count(2)


def test_examples_stay_grey_until_you_type_yours(page):
    loan = page.locator("[data-loan=borrowed]")
    grey = re.compile("example")
    expect(page.locator("#example-tag")).to_be_visible()
    page.locator("[data-loan=country]").select_option("US")
    expect(loan).to_have_value("50000")  # not 50 lakh dollars
    loan.click()
    page.keyboard.type("42000")
    expect(loan).to_have_value("42000")
    expect(loan).not_to_have_class(grey)
    page.locator("[data-loan=country]").select_option("GB")
    expect(loan).to_have_value("42000")
    for i in (0, 1):
        expect(page.locator("#example-tag")).to_be_visible()
        salary = ticket(page, i).locator("[data-job=salary]")
        expect(salary).to_have_class(grey)
        salary.click()
        page.keyboard.type("80000")
        expect(salary).to_have_value("80000")
    expect(page.locator("#example-tag")).to_be_hidden()
    page.locator("#save").click()
    page.reload()
    expect(page.locator("#example-tag")).to_be_hidden()
    expect(page.locator("[data-loan=rate_pct]")).to_have_class(grey)
    ticket(page, 0).locator("[data-job=country]").select_option("DE")
    expect(page.locator("#example-tag")).to_be_visible()


def test_with_only_us_jobs_it_says_it_assumes_you_stay(page):
    ticket(page, 1).locator("[data-job=country]").select_option("US")
    ticket(page, 1).locator("[data-job=city]").select_option("new-york")
    expect(page.locator("#facts")).to_contain_text("Assumes you get to stay in the US")
    expect(page.locator("#chances")).to_contain_text("This assumes you get to stay in the US")
    expect(page.locator("#chart .end", has_text="If you switch")).to_be_visible()
    expect(page.locator("#facts")).to_contain_text("If you switch jobs")
    expect(page.locator("#leave-label")).to_have_text("What if I switch jobs?")
    expect(page.locator("#why")).to_contain_text("The pay is the same.")
    page.locator("#add-job").click()  # London
    expect(page.locator("#chances")).not_to_contain_text("assumes you get to stay")


def test_a_salary_we_have_not_checked_says_why(page):
    ticket(page, 0).locator("[data-job=salary]").fill("300000")
    expect(page.locator("#error")).to_contain_text("up to $220,000")


def test_details_are_one_click_away(page):
    for words, inside in [("See it as numbers", "#years"), ("See every tax and bill", "#months"), ("Rate your jobs", "#matters")]:
        expect(page.locator(inside)).to_be_hidden()
        page.get_by_text(words, exact=True).click()
        expect(page.locator(inside)).to_be_visible()
    payment = ticket(page, 0).get_by_text("Loan payment")
    expect(payment).to_be_hidden()
    ticket(page, 0).get_by_text("More numbers").click()
    expect(payment).to_be_visible()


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
