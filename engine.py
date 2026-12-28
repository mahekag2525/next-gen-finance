"""Works out, month by month, when each job gets you debt-free. No web code in here.

Month 0 is the month you finish college.
"""

import heapq
from dataclasses import dataclass, field, replace

from taxes import taxes_for

LONGEST = 30 * 12  # stop looking for a debt-free date after 30 years
HAS_DIPS = {"IN", "IT"}  # countries where a small raise can leave you with less
COSTS = ("rent", "food", "transport", "health", "other", "sent_home")


def convert(amount, from_place, to_place):
    return amount / from_place["per_usd"] * to_place["per_usd"]


@dataclass
class Job:
    """One job. Money is in that country's own currency."""
    place: dict
    salary: float
    costs: dict                # per month, one number for each name in COSTS
    yearly_bonus: float = 0
    signing_bonus: float = 0
    raise_pct: float = 0
    moving: float = 0
    us_status: dict = field(default_factory=dict)  # visa and first_year, only used in the US

    def __post_init__(self):
        self._saved = {}  # the same few years get asked for hundreds of times

    def bills(self, working=True):
        """What a month costs. Nobody sends money home while they're still looking for a job."""
        return sum(cost for name, cost in self.costs.items() if working or name != "sent_home")

    def year(self, years_in, calendar_year):
        """An average month in one year of this job."""
        key = (years_in, calendar_year)
        if key not in self._saved:
            pay = (self.salary + self.yearly_bonus) * (1 + self.raise_pct / 100) ** years_in
            taxes = [(name, amount / 12) for name, amount
                     in taxes_for(pay, self.place, year=calendar_year, **self.us_status)]
            take_home = pay / 12 - sum(amount for _, amount in taxes)
            self._saved[key] = {"gross": pay / 12, "taxes": taxes, "take_home": take_home,
                                "left": take_home - self.bills()}
        return self._saved[key]

    def signing_bonus_after_tax(self, calendar_year):
        """The extra tax you pay in your first year because of the bonus comes off it."""
        def tax(pay):
            return sum(amount for _, amount
                       in taxes_for(pay, self.place, year=calendar_year, **self.us_status))
        pay = self.salary + self.yearly_bonus
        return self.signing_bonus - (tax(pay + self.signing_bonus) - tax(pay))


@dataclass
class Loan:
    """Money is already in the currency we show results in."""
    borrowed: float
    rate_pct: float
    study_years: float = 0   # 0 if interest doesn't build up while you study
    grace_months: int = 6    # after college, before payments start
    repay_years: int = 10
    currency: str = "USD"   # what the bank lent it in

    def owed_after_college(self):
        """What you owe the day you finish.

        Banks usually pay out the same amount each year, so the first year's money collects
        simple interest for all of college and the last year's money for one year. On average
        that is (years + 1) / 2 years of interest on the whole loan.
        """
        average_years = (self.study_years + 1) / 2 if self.study_years else 0
        return self.borrowed * (1 + self.rate_pct / 100 * average_years)


def monthly_payment(balance, yearly_rate_pct, years):
    """The fixed payment that clears a loan in the given number of years."""
    months = years * 12
    rate = yearly_rate_pct / 1200
    if rate == 0:
        return balance / months
    return balance * rate / (1 - (1 + rate) ** -months)


class Balance:
    """One loan while it's being paid off."""

    def __init__(self, loan):
        self.loan = loan
        self.owed = loan.owed_after_college()
        # During the break after college, interest is only charged on what you borrowed.
        self.base = min(loan.borrowed, self.owed)
        self.payment = None
        self.interest = self.owed - loan.borrowed

    def add_interest(self, month):
        if self.owed <= 0:
            return
        charged_on = self.base if month < self.loan.grace_months else self.owed
        added = min(charged_on, self.owed) * self.loan.rate_pct / 1200
        self.owed += added
        self.interest += added

    def due(self, month):
        if month < self.loan.grace_months or self.owed <= 0:
            return 0
        if self.payment is None:  # set once, when payments start
            before_interest = self.owed / (1 + self.loan.rate_pct / 1200)
            self.payment = monthly_payment(before_interest, self.loan.rate_pct, self.loan.repay_years)
        return min(self.payment, self.owed)

    def pay(self, amount):
        amount = min(amount, self.owed)
        self.owed -= amount
        if self.owed < 0.005:  # less than a cent
            self.owed = 0
        return amount


def pay_extra(balances, amount):
    """Put extra money on the loan with the highest interest first, then the next one.

    That order always costs the least interest. A heap gives us the highest rate each time.
    """
    heap = [(-b.loan.rate_pct, i) for i, b in enumerate(balances) if b.owed > 0]
    heapq.heapify(heap)
    paid = 0
    while heap and amount - paid > 0:
        _, i = heapq.heappop(heap)
        paid += balances[i].pay(amount - paid)
    return paid


def simulate(plan, loans, show, start, extra_pct=50, late_months=0, months=LONGEST):
    """Go month by month and return when the debt is gone and what you're worth each year.

    plan is [(job, months at it), ...]; the last one can have None for "from then on".
    start is (year, month) of finishing college. While you look for a job you still pay to live
    in the first job's city.
    """
    balances = [Balance(loan) for loan in loans if loan.borrowed > 0]
    savings = lowest = 0.0
    worth = [savings - sum(b.owed for b in balances)]
    debt_free = 0 if not balances else None
    calendar = _job_calendar(plan, months, late_months)

    for month, (job, months_in) in enumerate(calendar):
        year = start[0] + (start[1] - 1 + month) // 12
        money = -job.bills(working=False) if months_in is None else job.year(months_in // 12, year)["left"]
        if months_in == 0:
            money += job.signing_bonus_after_tax(year) - job.moving
        money = convert(money, job.place, show)

        for balance in balances:
            balance.add_interest(month)
        due = sum(balance.pay(balance.due(month)) for balance in balances)
        money -= due
        # Extra payments only come out of money you really have.
        spare = min(money, savings + money)
        if spare > 0 and months_in is not None:
            money -= pay_extra(balances, spare * extra_pct / 100)
        savings += money
        lowest = min(lowest, savings)

        owed = sum(b.owed for b in balances)
        if debt_free is None and owed == 0 and savings >= 0:
            debt_free = month + 1
        if (month + 1) % 12 == 0:
            worth.append(savings - owed)
        if debt_free is not None and len(worth) > 10:
            break  # nothing after this gets shown

    return {
        "debt_free": debt_free,
        "worth": worth[:11],
        "interest": sum(b.interest for b in balances),
        "payment": sum(b.payment or 0 for b in balances),  # the fixed payment each month
        "short": -lowest,  # the most you'd ever need from somewhere else to cover your bills
    }


def _job_calendar(plan, months, late_months):
    """Which job you're at each month, and how long you've been there. None means still looking."""
    calendar = [(plan[0][0], None)] * late_months
    for job, length in plan:
        room = months - len(calendar)
        length = room if length is None else min(length, room)
        calendar += [(job, i) for i in range(length)]
    return calendar


def salary_needed(job, loans, show, start, goal_months, **options):
    """Lowest salary that gets you debt-free within goal_months, or None if none does.

    More salary means a faster payoff, so we can binary search. In India and Italy that isn't always
    true: just above some limits a raise costs you a little. So there we also try every salary up to
    8% lower, which is wider than any of those dips.
    """
    step = job.place["step"]

    def works(steps):
        trial = replace(job, salary=steps * step)
        result = simulate([(trial, None)], loans, show, start, months=goal_months, **options)
        return result["debt_free"] is not None

    low, high = 0, job.place["max_salary"] // step
    if not works(high):
        return None
    while low < high:
        middle = (low + high) // 2
        if works(middle):
            high = middle
        else:
            low = middle + 1
    if job.place["country"] in HAS_DIPS:
        low = next((steps for steps in range(low - low * 8 // 100, low) if works(steps)), low)
    return low * step


def money_ratings(results, has_debt):
    """5 for the job that's best with money. The others get a share of 5."""
    if has_debt:
        # Twice as long to be debt-free means half the points.
        months = [r["debt_free"] for r in results]
        best = min((m for m in months if m), default=None)
        return [5 * best / m if m else 0 for m in months]
    saved = [max(r["worth"][5], 0) for r in results]
    best = max(saved)
    return [5 * s / best if best else 0 for s in saved]


def score(ratings, weights):
    """Weighted average out of 100: the dot product of ratings and weights."""
    total = sum(weights)
    if total == 0:
        return None
    return 100 * sum(r * w for r, w in zip(ratings, weights)) / (5 * total)
