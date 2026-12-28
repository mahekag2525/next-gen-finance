"""Plays out 1,000 possible futures, because nobody knows what will really happen.

engine.py answers "when am I debt-free if everything goes to plan?". This asks "how often does it
work out?". Three things change from one future to the next: the H-1B visa lottery, exchange rates
and raises. All 1,000 futures move forward one month at a time together, as NumPy arrays.
"""

import numpy as np

from engine import monthly_payment
from taxes import taxes_for

COUNT = 1_000
MONTHS = 15 * 12
RAISE_SWING = 2  # raises land within about 2 points of what you typed, two times out of three

# The chance of being picked in one year's lottery, by the job's wage level. These are what the
# government expected when it made the rule (90 FR 60864), not real results. Being picked only means
# your employer can apply. We assume they do and that it's approved.
# 0 is for an employer who won't sponsor you, so you're never picked.
H1B_ODDS = {0: 0, 1: 0.1529, 2: 0.3058, 3: 0.4587, 4: 0.6116}


class World:
    """The luck in every future. The same luck is used for every job, so the comparison is fair."""

    def __init__(self, places, count=COUNT, months=MONTHS, seed=225, luck=True):
        random = np.random.default_rng(seed)  # a fixed seed gives the same answer every time
        self.count, self.months = count, months
        self.lottery = random.random((3, count))  # one draw a year. Below your odds means picked
        self.raise_luck = random.normal(0, RAISE_SWING if luck else 0, (months // 12 + 1, count))
        self.value = {}  # currency -> what it's worth in dollars compared to today, [month][future]
        for place in places:
            currency = place["currency"]
            if currency not in self.value:
                # Each currency gets its own luck, so adding a job doesn't change the other jobs.
                own = np.random.default_rng([seed, *currency.encode()])
                swing = place["yearly_swing"] / 100 if luck else 0
                self.value[currency] = np.exp(np.cumsum(own.normal(0, swing / 12**0.5, (months, count)), axis=0))


    def picked(self, level, tries):
        """Which futures get picked at least once. Each year is a separate draw."""
        return (self.lottery[:tries] < H1B_ODDS[level]).any(axis=0)


def lottery_tries(start, late_months, opt_months):
    """The lottery is once a year, in March, and you need a job first."""
    first_march = (3 - start[1]) % 12 or 12
    return sum(late_months <= month < opt_months for month in range(first_march, opt_months, 12))


class Pay:
    """Money left each month in one job, for every future at once."""

    def __init__(self, job, world):
        self.job, self.curves = job, {}
        growth = 1 + np.maximum(job.raise_pct + world.raise_luck, 0) / 100
        growth[0] = 1  # no raise in your first year
        self.pay = (job.salary + job.yearly_bonus) * np.cumprod(growth, axis=0)
        # Working out tax 1,000 times a year is slow. Work it out at 200 salaries and read between them.
        self.salaries = np.linspace(0, self.pay.max(), 200)

    def left(self, year_in, calendar_year):
        # The only rule that changes with the year is the F-1 one, which stops after 5 years.
        first_year = self.job.us_status.get("first_year")
        key = None if first_year is None else calendar_year < first_year + 5
        if key not in self.curves:
            self.curves[key] = [
                salary - sum(tax for _, tax in taxes_for(salary, self.job.place, year=calendar_year,
                                                         **self.job.us_status))
                for salary in self.salaries]
        return np.interp(self.pay[year_in], self.salaries, self.curves[key]) / 12 - self.job.bills()


def play(job, loans, show, start, world, extra_pct=50, late_months=0, home=None, stays=None,
         opt_months=36):
    """The month each future gets debt-free, or infinity if it doesn't happen in time.

    home is where you go if you have to leave, and stays says which futures get to stay.
    """
    loans = sorted((loan for loan in loans if loan.borrowed > 0), key=lambda loan: -loan.rate_pct)
    owed = [np.full(world.count, float(loan.owed_after_college())) for loan in loans]
    due = [None] * len(loans)
    savings = np.zeros(world.count)
    done = np.full(world.count, np.inf)
    here, there = Pay(job, world), Pay(home, world) if home else None

    def in_show(amount, place, month):
        moved = world.value[place["currency"]][month] / world.value[show["currency"]][month]
        return amount / place["per_usd"] * show["per_usd"] * moved

    def month_at(pay, months_in, month):
        """What one month brings in, in the currency we show."""
        year = start[0] + (start[1] - 1 + month) // 12
        if months_in < 0:
            return in_show(np.full(world.count, -pay.job.bills(working=False)), pay.job.place, month)
        money = pay.left(months_in // 12, year)
        if months_in == 0:
            money = money + pay.job.signing_bonus_after_tax(year) - pay.job.moving
        return in_show(money, pay.job.place, month)

    for month in range(world.months):
        money = month_at(here, month - late_months, month)
        if there and month >= opt_months:
            money = np.where(stays, money, month_at(there, month - opt_months, month))

        # A loan is in its own currency, so what it costs you moves with the exchange rate.
        prices = [world.value[loan.currency][month] / world.value[show["currency"]][month] for loan in loans]
        for i, loan in enumerate(loans):
            waiting = month < loan.grace_months
            charged_on = np.minimum(owed[i], loan.borrowed) if waiting else owed[i]
            if month == loan.grace_months:
                due[i] = monthly_payment(owed[i], loan.rate_pct, loan.repay_years)
            owed[i] = owed[i] + charged_on * loan.rate_pct / 1200
            if not waiting:
                paid = np.minimum(due[i], owed[i])
                owed[i] = owed[i] - paid
                money = money - paid * prices[i]

        if month >= late_months:
            extra = np.maximum(np.minimum(money, savings + money), 0) * extra_pct / 100
            for i, price in enumerate(prices):  # highest interest first
                paid = np.minimum(extra / price, owed[i])
                owed[i] = owed[i] - paid
                extra = extra - paid * price
                money = money - paid * price
        savings = savings + money

        is_free = (sum(owed) < 0.005 * len(loans)) & (savings >= 0)
        done = np.where(is_free & np.isinf(done), month + 1, done)
        if not np.isinf(done).any():
            break
    return done


def middle(months, share):
    """The month by which this share of the futures are debt-free. None if it's too far away."""
    if not len(months):
        return None
    value = np.sort(months)[min(int(len(months) * share), len(months) - 1)]
    return None if np.isinf(value) else int(value)


def futures(plan):
    """How often each job works out. Only makes sense if there's a loan."""
    world = World([plan.show, *(job.place for job in plan.jobs), *plan.loan_places])
    tries = lottery_tries(plan.start, plan.late_months, plan.opt_months)
    home = home_job(plan)

    answers = []
    for job, level in zip(plan.jobs, plan.wage_levels):
        on_f1 = job.us_status.get("visa", "resident") != "resident"
        can_leave = on_f1 and home is not None
        picked = world.picked(level, tries)
        done = play(job, plan.loans, plan.show, plan.start, world, plan.extra_pct, plan.late_months,
                    home if can_leave else None, picked, plan.opt_months)
        answers.append({
            "by_year": [float((done <= year * 12).mean()) for year in range(1, 16)],
            "early": middle(done, 0.1),
            "typical": middle(done, 0.5),
            "late": middle(done, 0.9),
            "visa": {
                "picked": float(picked.mean()),
                "if_picked": middle(done[picked], 0.5),
                "if_not": middle(done[~picked], 0.5),
            } if can_leave else None,
        })
    return {"count": COUNT, "tries": tries, "jobs": answers}


def home_job(plan):
    """Where you'd go without a visa: the job picked in "what if I have to leave", or the first one abroad."""
    if plan.leave and plan.jobs[plan.leave[2]].place["country"] != "US":
        return plan.jobs[plan.leave[2]]
    return next((job for job in plan.jobs if job.place["country"] != "US"), None)
