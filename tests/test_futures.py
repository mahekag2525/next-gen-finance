import numpy as np
import pytest

import db
import engine
import futures
from engine import Job, Loan
from taxes import taxes_for

START = (2029, 5)
F1 = {"visa": "f1_india", "first_year": 2025}


def place(country, city):
    return db.get_place(db.connect(), country, city)


@pytest.fixture
def chicago():
    costs = {"rent": 1780, "food": 915, "transport": 140, "health": 140, "other": 230}
    return Job(place("US", "chicago"), 90_000, costs, raise_pct=3, signing_bonus=5_000, us_status=F1)


@pytest.fixture
def bengaluru():
    costs = {"rent": 10_000, "food": 23_400, "transport": 9_000, "health": 0, "other": 5_300}
    return Job(place("IN", "bengaluru"), 2_500_000, costs, raise_pct=6, moving=100_000)


def rupee_loan(amount, rate=10, **more):
    return Loan(amount / 92.85, rate, study_years=4, currency="INR", **more)


def world(*jobs, **options):
    return futures.World([job.place for job in jobs], **options)


@pytest.mark.parametrize("late_months", [0, 4])
@pytest.mark.parametrize("loans", [
    [rupee_loan(5_000_000)],
    [rupee_loan(3_000_000), rupee_loan(2_000_000, 12, grace_months=12), rupee_loan(500_000, 0)],
])
def test_without_luck_it_matches_the_normal_calculator(chicago, bengaluru, loans, late_months):
    """Two separate pieces of code have to agree, so a mistake in one of them shows up here."""
    chicago.costs["sent_home"], bengaluru.costs["sent_home"] = 200, 5_000
    calm = world(chicago, bengaluru, luck=False, count=3, months=360)
    for plan, home in [([(chicago, None)], None), ([(bengaluru, None)], None),
                       ([(chicago, 36 - late_months), (bengaluru, None)], bengaluru)]:
        expected = engine.simulate(plan, loans, chicago.place, START, late_months=late_months)
        answer = futures.play(plan[0][0], loans, chicago.place, START, calm, late_months=late_months,
                              home=home, stays=np.zeros(3, bool))
        assert answer == pytest.approx([expected["debt_free"]] * 3, abs=1)  # tax is read off a curve


def test_the_lottery_is_as_likely_as_it_should_be(chicago):
    for level, odds in futures.H1B_ODDS.items():
        picked = world(chicago, count=20_000).picked(level, 3).mean()
        assert picked == pytest.approx(1 - (1 - odds) ** 3, abs=0.02)


@pytest.mark.parametrize("start, late_months, opt_months, tries", [
    ((2029, 5), 0, 36, 3), ((2029, 5), 11, 36, 2), ((2029, 12), 0, 36, 3), ((2029, 3), 0, 36, 2),
    ((2029, 5), 36, 36, 0), ((2029, 5), 0, 12, 1), ((2029, 5), 11, 12, 0),
])
def test_you_need_a_job_before_you_can_enter_the_lottery(start, late_months, opt_months, tries):
    assert futures.lottery_tries(start, late_months, opt_months) == tries


def test_staying_is_faster_than_leaving_here(chicago, bengaluru):
    luck = world(chicago, bengaluru)
    loans = [rupee_loan(6_000_000)]
    stay = futures.play(chicago, loans, chicago.place, START, luck)
    leave = futures.play(chicago, loans, chicago.place, START, luck, home=bengaluru, stays=np.zeros(1000, bool))
    assert np.median(stay) < np.median(leave)


def test_the_same_numbers_give_the_same_answer(chicago, bengaluru):
    loans = [rupee_loan(5_000_000)]
    first, second = (futures.play(chicago, loans, chicago.place, START, world(chicago, bengaluru)) for _ in range(2))
    assert (first == second).all()


def test_reading_tax_off_a_curve_is_close_enough():
    conn = db.connect()
    typical = {country["code"]: country["typical"] for country in db.list_countries(conn)}
    for city in db.list_cities(conn):
        somewhere = db.get_place(conn, city["country"], city["id"])
        status = F1 if city["country"] == "US" else {}
        for times in (0.7, 1, 2.2):
            job = Job(somewhere, typical[city["country"]] * times, dict.fromkeys(engine.COSTS, 0),
                      raise_pct=4, us_status=status)
            pay = futures.Pay(job, world(job, count=100))
            for year in (0, 5, 14):
                exact = [(salary - sum(tax for _, tax in taxes_for(salary, somewhere, year=2029 + year, **status))) / 12
                         for salary in pay.pay[year]]
                assert pay.left(year, 2029 + year) == pytest.approx(exact, rel=0.005), city["name"]
