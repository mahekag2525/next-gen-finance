"""Checks everything people type before any maths happens. The messages are shown to them."""

import math
from dataclasses import dataclass

import db
from engine import COSTS, Job, Loan, convert

THINGS = ("family", "career", "lifestyle")
VISAS = ("f1_india", "f1_other", "resident")


class BadInput(ValueError):
    """Something we can't use, with a message that says how to fix it."""


@dataclass
class Plan:
    jobs: list
    ratings: list
    loans: list
    show: dict
    start: tuple
    us_status: dict
    weights: list
    extra_pct: float
    goal_years: int
    late_months: int
    leave: tuple | None
    wage_levels: list
    opt_months: int
    loan_places: list


def readable(value):
    """Commas in big numbers, but not in years."""
    return str(value) if 1900 <= value <= 2100 else f"{value:,}"


def number(data, key, label, low, high, default=None):
    value = data.get(key, default)
    # True counts as 1 in Python, and NaN slips past every comparison, so check for both
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise BadInput(f"{label} is empty. Type a number to see your answer." if value is None
                       else f"{label} needs a number.")
    if not low <= value <= high:
        raise BadInput(f"{label} has to be between {readable(low)} and {readable(high)}.")
    return value


def whole(data, key, label, low, high, default=None):
    value = number(data, key, label, low, high, default)
    if value != int(value):
        raise BadInput(f"{label} has to be a whole number.")
    return int(value)


def section(data, key, default=None):
    value = data.get(key, default)
    if not isinstance(value, dict):
        raise BadInput("Something is missing. Reload the page and try again.")
    return value


def items(data, key, low, high, message):
    value = data.get(key)
    if not isinstance(value, list) or not low <= len(value) <= high or not all(isinstance(v, dict) for v in value):
        raise BadInput(message)
    return value


def read_plan(conn, data):
    what_if = section(data, "what_if", {})
    salary_change = 1 + number(what_if, "salary_pct", "The salary change", -50, 50, 0) / 100
    rate_up = number(what_if, "rate_up", "The interest change", -5, 10, 0)
    late_months = whole(what_if, "late_months", "Months without a job", 0, 24, 0)
    currency_change = 1 + number(what_if, "currency_pct", "The exchange rate change", -50, 50, 0) / 100

    finish = section(data, "finish")
    start = (whole(finish, "year", "The year you finish", 2025, 2040),
             whole(finish, "month", "The month you finish", 1, 12))

    visa = data.get("visa")
    if visa not in VISAS:
        raise BadInput("Pick what you'd be in the US from the list.")
    us_status = {"visa": visa}
    if visa != "resident":
        us_status["first_year"] = whole(data, "first_year", "The year you came to the US", 2000, 2040)

    loans_in = items(data, "loans", 0, 3, "You can add up to 3 loans.")
    show = db.get_country(conn, str(data.get("show")))
    if show is None:
        raise BadInput("Pick a currency to show results in.")

    # "What if the exchange rate moves" is about the currency of your first loan.
    moving_currency = None
    if loans_in:
        first = db.get_country(conn, str(loans_in[0].get("country")))
        moving_currency = first and first["currency"]

    def with_change(place):
        if place["currency"] == moving_currency:
            place = {**place, "per_usd": place["per_usd"] * currency_change}
        return place

    show = with_change(show)
    loans = [read_loan(conn, loan, i + 1, show, rate_up, with_change) for i, loan in enumerate(loans_in)]

    jobs_in = items(data, "jobs", 1, 3, "Compare between 1 and 3 jobs.")
    jobs, ratings = [], []
    for letter, job_in in zip("ABC", jobs_in):
        job = read_job(conn, job_in, letter, us_status, with_change)
        if job.salary is not None:
            job.salary *= salary_change
        elif not any(loan.borrowed > 0 for loan in loans):
            raise BadInput(f"Add a loan first, or type a salary for job {letter}.")
        jobs.append(job)
        given = section(job_in, "ratings")
        ratings.append([number(given, thing, f"Your {thing} rating", 1, 5) for thing in THINGS])

    weights = section(data, "weights")
    return Plan(
        jobs=jobs,
        ratings=ratings,
        loans=loans,
        show=show,
        start=start,
        us_status=us_status,
        weights=[number(weights, thing, f"How much {thing} matters", 0, 5) for thing in ("money", *THINGS)],
        extra_pct=number(data, "extra_pct", "Extra for the loan", 0, 100),
        goal_years=whole(data, "goal_years", "Your goal", 1, 15),
        late_months=late_months,
        leave=read_leave(data.get("leave"), len(jobs)),
        wage_levels=[whole(job, "wage_level", f"The pay level for job {letter}", 0, 4, 1)
                     for letter, job in zip("ABC", jobs_in)],
        opt_months=12 if data.get("stem") is False else 36,  # OPT, plus two years with a STEM degree
        loan_places=[db.get_country(conn, str(loan["country"])) for loan in loans_in],
    )


def read_loan(conn, data, position, show, rate_up, with_change):
    where = f"for loan {position}"
    country = db.get_country(conn, str(data.get("country")))
    if country is None:
        raise BadInput(f"Pick the currency {where}.")
    rate = number(data, "rate_pct", f"Interest {where}", 0, 30)
    return Loan(
        borrowed=convert(number(data, "borrowed", f"The amount {where}", 0, 100_000_000),
                         with_change(country), show),
        rate_pct=max(rate + rate_up, 0) if rate else 0,
        study_years=whole(data, "study_years", f"Years of college {where}", 0, 8),
        grace_months=whole(data, "grace_months", f"The break after college {where}", 0, 24),
        repay_years=whole(data, "repay_years", f"Years to repay {where}", 1, 30),
        currency=country["currency"],
    )


def read_job(conn, data, letter, us_status, with_change):
    where = f"for job {letter}"
    if data.get("country") == "other":
        place = read_other_country(data, where)
    else:
        place = db.get_place(conn, str(data.get("country")), str(data.get("city")))
        if place is None:
            raise BadInput(f"Pick a country and city {where}.")
        place = with_change(place)

    top = place["max_salary"]
    no_offer = data.get("no_offer") is True
    salary = data.get("salary")
    if not no_offer and isinstance(salary, (int, float)) and salary > top:
        raise BadInput(f"We've only checked the taxes for salaries up to {place['symbol']}{top:,} there. "
                       f"Lower the salary {where} to see your answer.")
    costs_in = section(data, "costs")
    return Job(
        place=place,
        salary=None if no_offer else number(data, "salary", f"Salary {where}", 1, top),
        yearly_bonus=0 if no_offer else number(data, "yearly_bonus", f"Yearly bonus {where}", 0, top),
        signing_bonus=0 if no_offer else number(data, "signing_bonus", f"Signing bonus {where}", 0, top),
        raise_pct=number(data, "raise_pct", f"Yearly raise {where}", 0, 20),
        moving=number(data, "moving", f"Moving cost {where}", 0, top),
        costs={name: number(costs_in, name, f"{name.capitalize().replace('_', ' ')} {where}", 0, top,
                             0 if name == "sent_home" else None) for name in COSTS},
        us_status=us_status if place["country"] == "US" else {},
    )


def read_other_country(data, where):
    """We don't have the tax rules, so work out a rate from any payslip from that country."""
    name = str(data.get("name") or "").strip()[:40] or "Another country"
    currency = "".join(c for c in str(data.get("currency") or "").upper() if c.isascii() and c.isalpha())[:3]
    if len(currency) != 3:
        raise BadInput(f"Type the 3 letter currency code {where}, like JPY.")
    per_usd = number(data, "per_usd", f"The exchange rate {where}", 0.0001, 1_000_000)
    before = number(data, "payslip_before", f"Pay before tax {where}", 1, 10**12)
    after = number(data, "payslip_after", f"Pay after tax {where}", 0, 10**12)
    if after > before:
        raise BadInput(f"Pay after tax can't be more than pay before tax {where}.")
    top = round(300_000 * per_usd) or 1
    return {
        "id": "other", "country": "other", "country_name": name, "city": name,
        "airport": name[:3].upper(), "state": None, "currency": currency, "symbol": f"{currency} ",
        "per_usd": per_usd, "max_salary": max(top, 1), "step": max(round(per_usd * 100), 1),
        "yearly_swing": 10, "tax_year": "your payslip", "payslip_rate": 1 - after / before,
    }


def read_leave(data, job_count):
    """'What if I can't stay': (job to leave, years there, job to go to)."""
    if data is None:
        return None
    if not isinstance(data, dict):
        raise BadInput("Something is missing. Reload the page and try again.")
    first = whole(data, "from", "The job you'd leave", 0, job_count - 1)
    then = whole(data, "to", "The job you'd go to", 0, job_count - 1)
    if first == then:
        raise BadInput("Pick two different jobs for leaving.")
    return first, whole(data, "years", "Years before you leave", 1, 9), then
