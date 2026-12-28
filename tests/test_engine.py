import pytest

import db
import engine
from engine import Job, Loan

USD = {"per_usd": 1}
START = (2029, 5)


def job(take_home_a_month, costs=0, **more):
    """A job in a made-up country with no tax."""
    place = {"country": "other", "payslip_rate": 0, "per_usd": 1, "max_salary": 1_000_000, "step": 100}
    all_costs = dict.fromkeys(engine.COSTS, 0) | {"rent": costs}
    return Job(place, take_home_a_month * 12, all_costs, **more)


def run(the_job, *loans, **options):
    return engine.simulate([(the_job, None)], list(loans), USD, START, **options)


def test_monthly_payment():
    # $30,000 at 6% over 10 years is a textbook $333.06 a month
    assert engine.monthly_payment(30_000, 6, 10) == pytest.approx(333.06, abs=0.01)
    assert engine.monthly_payment(12_000, 0, 10) == pytest.approx(100)


def test_interest_builds_up_while_you_study():
    # 10,000 a year for 4 years at 10%: 4 + 3 + 2 + 1 = 10 years of interest on 10,000
    loan = Loan(40_000, 10, study_years=4)
    assert loan.owed_after_college() == pytest.approx(40_000 + 10_000)
    assert Loan(40_000, 10, study_years=0).owed_after_college() == 40_000


def test_paying_only_whats_due_takes_the_full_term():
    result = run(job(5_000), Loan(30_000, 6, grace_months=0, repay_years=10), extra_pct=0)
    assert result["debt_free"] == 120
    assert result["interest"] == pytest.approx(333.06 * 120 - 30_000, abs=1)


def test_payments_start_after_the_break_with_simple_interest_added():
    result = run(job(5_000), Loan(30_000, 6, grace_months=6, repay_years=10), extra_pct=0)
    assert result["debt_free"] == 126
    owed = 30_000 + 30_000 * 0.06 / 2  # half a year of simple interest
    payment = engine.monthly_payment(owed, 6, 10)
    assert result["interest"] == pytest.approx(payment * 120 - 30_000, abs=1)


def test_putting_everything_on_the_loan_is_fastest():
    loan = Loan(30_000, 6, grace_months=0)
    slow, medium, fast = (run(job(3_000, 1_000), loan, extra_pct=p) for p in (0, 50, 100))
    assert fast["debt_free"] < medium["debt_free"] < slow["debt_free"]
    assert fast["interest"] < medium["interest"] < slow["interest"]
    # 2,000 a month at 6%: 30,000 plus a little interest takes 16 months
    assert fast["debt_free"] == 16


def test_extra_money_goes_to_the_highest_interest_first():
    cheap, expensive = engine.Balance(Loan(1_000, 3)), engine.Balance(Loan(1_000, 12))
    assert engine.pay_extra([cheap, expensive], 1_200) == 1_200
    assert expensive.owed == 0 and cheap.owed == pytest.approx(800)


def test_money_never_appears_or_disappears():
    """Savings minus debt has to equal everything earned minus everything spent and all interest."""
    result = run(job(3_000, 1_200, moving=2_000), Loan(20_000, 8, study_years=4), Loan(5_000, 4))
    borrowed = 25_000
    assert result["worth"][10] == pytest.approx(1_800 * 120 - 2_000 - borrowed - result["interest"], abs=0.01)


def test_a_job_that_doesnt_cover_the_loan_is_never_debt_free():
    result = run(job(1_000, 950), Loan(100_000, 10))
    assert result["debt_free"] is None
    assert result["worth"][10] < result["worth"][0]


def test_starting_late_costs_you_time():
    loan = Loan(30_000, 6)
    on_time, late = run(job(3_000, 1_000), loan), run(job(3_000, 1_000), loan, late_months=3)
    assert late["debt_free"] >= on_time["debt_free"] + 3


def test_leaving_for_another_job():
    good, small = job(4_000, 1_000), job(1_000, 500)
    loan = Loan(60_000, 8)
    stay = engine.simulate([(good, None)], [loan], USD, START)
    leave = engine.simulate([(good, 12), (small, None)], [loan], USD, START)
    assert leave["worth"][1] == pytest.approx(stay["worth"][1])
    assert leave["debt_free"] is None or leave["debt_free"] > stay["debt_free"]


def test_no_loan_means_debt_free_from_day_one():
    assert run(job(2_000))["debt_free"] == 0


def test_signing_bonus_is_taxed():
    place = db.get_place(db.connect(), "US", "austin")
    signed = Job(place, 90_000, dict.fromkeys(engine.COSTS, 0), signing_bonus=10_000)
    # 22% income tax plus 7.65% Social Security and Medicare
    assert signed.signing_bonus_after_tax(2029) == pytest.approx(10_000 * (1 - 0.22 - 0.0765))


@pytest.mark.parametrize("country, city", [
    ("US", "new-york"), ("IN", "mumbai"), ("GB", "london"), ("CA", "toronto"), ("SG", "singapore"),
    ("AE", "dubai"), ("DE", "berlin"), ("FR", "paris"), ("NL", "amsterdam"), ("IE", "dublin"),
    ("ES", "madrid"), ("IT", "milan"),
])
def test_salary_needed_is_the_lowest_that_works(country, city):
    place = db.get_place(db.connect(), country, city)
    costs = dict.fromkeys(engine.COSTS, 0) | {"rent": 600 * place["per_usd"]}
    the_job, loans = Job(place, 1, costs), [Loan(20_000, 9, study_years=4)]
    answer = engine.salary_needed(the_job, loans, USD, START, 60)

    def debt_free(salary):
        trial = Job(place, salary, costs)
        return engine.simulate([(trial, None)], loans, USD, START, months=60)["debt_free"]
    assert debt_free(answer) is not None
    assert debt_free(answer - place["step"]) is None


def test_salary_needed_gives_up_when_nothing_is_enough():
    assert engine.salary_needed(job(1), [Loan(10**9, 5)], USD, START, 60) is None


def test_scores():
    assert engine.score([5, 5, 5, 5], [1, 2, 3, 4]) == pytest.approx(100)
    assert engine.score([5, 1], [1, 0]) == pytest.approx(100)  # weight 0 means it doesn't count
    assert engine.score([5, 1], [0, 0]) is None
    months = [{"debt_free": 24}, {"debt_free": 48}, {"debt_free": None}]
    assert engine.money_ratings(months, has_debt=True) == [5, 2.5, 0]


def test_short_is_how_far_below_zero_you_go():
    # Earns nothing extra and spends 100 more than the pay every month for a year
    place = db.get_place(db.connect(), "AE", "dubai")
    broke = Job(place, 12_000, dict.fromkeys(engine.COSTS, 0) | {"rent": 1_100})
    result = engine.simulate([(broke, None)], [], place, START, months=12)
    assert result["short"] == pytest.approx(1_200)
    rich = Job(place, 24_000, broke.costs)
    assert engine.simulate([(rich, None)], [], place, START, months=12)["short"] == 0


def test_salary_needed_does_not_skip_past_a_dip(monkeypatch):
    """In India, 50.8 lakh leaves you with a little more than 51.5 lakh does. A plain binary search
    lands on 51.5, sees that it isn't enough, and never looks lower."""
    place = db.get_place(db.connect(), "IN", "bengaluru")
    trial = Job(place, 1, dict.fromkeys(engine.COSTS, 0) | {"rent": 320_382})
    loans = [Loan(5_000, 0, repay_years=5)]

    def works(salary):
        plan = [(engine.replace(trial, salary=salary), None)]
        return engine.simulate(plan, loans, USD, START, months=60)["debt_free"] is not None

    lowest = next(salary for salary in range(0, 6_000_000, place["step"]) if works(salary))
    assert engine.salary_needed(trial, loans, USD, START, 60) == lowest == 5_080_000
    monkeypatch.setattr(engine, "HAS_DIPS", set())
    assert engine.salary_needed(trial, loans, USD, START, 60) == 5_250_000  # the old, wrong answer


def test_you_only_send_money_home_once_you_have_a_job():
    sender = job(4_000, costs=1_000)
    sender.costs["sent_home"] = 500
    assert sender.year(0, 2029)["left"] == pytest.approx(2_500)
    waiting = engine.simulate([(sender, None)], [], sender.place, (2029, 5), late_months=12)
    assert waiting["worth"][1] == pytest.approx(-12_000)
