"""The website, its JSON API and the PDF download."""

import os
from contextlib import closing

from flask import Flask, Response, jsonify, render_template, request

import db
import engine
import futures
from engine import COSTS
from inputs import BadInput, read_plan
from pdf import make_pdf

app = Flask(__name__, static_folder="public", static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 20_000  # nobody needs to send us more than this


@app.errorhandler(BadInput)
def bad_input(error):
    return jsonify(error=str(error)), 400


@app.after_request
def protect(response):
    # Only run scripts, styles and fonts from this site, and never inside someone else's page.
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/")
def home():
    with closing(db.connect()) as conn:
        places = {"countries": db.list_countries(conn), "cities": db.list_cities(conn)}
    # Vercel counts visits without cookies. The script only exists there, so skip it on a laptop.
    return render_template("index.html", places=places, count_visits="VERCEL" in os.environ)


@app.post("/api/compare")
def compare():
    return jsonify(work_out(read_request()))


@app.post("/api/plan.pdf")
def download():
    data = read_request()
    return Response(make_pdf(work_out(data)), mimetype="application/pdf", headers={
        "Content-Disposition": "attachment; filename=my-debt-free-plan.pdf"})


def read_request():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise BadInput("Something went wrong reading your numbers. Reload the page and try again.")
    return data


def work_out(data):
    """Everything the page and the PDF need, from one set of answers."""
    with closing(db.connect()) as conn:
        plan = read_plan(conn, data)
        # The same answers without the "what if" changes, so we can say what they cost you.
        calm = read_plan(conn, {**data, "what_if": {}}) if data.get("what_if") else plan

    has_debt = any(loan.borrowed > 0 for loan in plan.loans)

    def salary_for(job, months):
        return engine.salary_needed(job, plan.loans, plan.show, plan.start, months,
                                    extra_pct=plan.extra_pct, late_months=plan.late_months)

    jobs, results = [], []
    for job, calm_job in zip(plan.jobs, calm.jobs):
        needed = salary_for(job, plan.goal_years * 12) if has_debt else None
        if job.salary is None:  # "I don't have an offer yet"
            job.salary = needed or job.place["max_salary"]
            calm_job.salary = job.salary

        result = run(plan, [(job, None)])
        before = run(calm, [(calm_job, None)])
        results.append(result)
        jobs.append(describe(plan, job, result) | {
            "needed": needed,
            "debt_free_before": before["debt_free"],
        })

    # What the slower jobs would have to pay to get you debt-free just as fast as the best one
    fastest = min((r["debt_free"] for r in results if r["debt_free"]), default=None)
    for job, shown, result in zip(plan.jobs, jobs, results):
        is_slower = fastest is not None and result["debt_free"] != fastest
        shown["match"] = salary_for(job, fastest) if is_slower else None

    for job, rating, own in zip(jobs, engine.money_ratings(results, has_debt), plan.ratings):
        job["score"] = engine.score([rating, *own], plan.weights)

    leave = None
    if plan.leave:
        first, years, then = plan.leave
        result = run(plan, [(plan.jobs[first], years * 12), (plan.jobs[then], None)])
        leave = {"from": first, "to": then, "years": years, **outcome(plan, result)}

    return {
        "show": {"currency": plan.show["currency"], "symbol": plan.show["symbol"]},
        "has_debt": has_debt,
        "owed": sum(loan.owed_after_college() for loan in plan.loans),
        "borrowed": sum(loan.borrowed for loan in plan.loans),
        "start": plan.start,
        "goal_years": plan.goal_years,
        "extra_pct": plan.extra_pct,
        "jobs": jobs,
        "leave": leave,
        "futures": futures.futures(plan) if has_debt else None,
    }


def run(plan, steps):
    return engine.simulate(steps, plan.loans, plan.show, plan.start,
                           extra_pct=plan.extra_pct, late_months=plan.late_months)


def month_after(start, months):
    years, month = divmod(start[1] - 1 + months, 12)
    return [start[0] + years, month + 1]


def outcome(plan, result):
    done = result["debt_free"]
    return {
        "debt_free": done,
        "date": None if done is None else month_after(plan.start, done),
        "interest": result["interest"],
        "payment": result["payment"],
        "short": result["short"],
        "worth": result["worth"],
    }


def describe(plan, job, result):
    place = job.place
    first_year = plan.start[0] + (plan.start[1] - 1 + plan.late_months) // 12
    month = job.year(0, first_year)

    def shown(amount):
        return engine.convert(amount, place, plan.show)

    on_f1 = place["country"] == "US" and plan.us_status["visa"] != "resident"
    return outcome(plan, result) | {
        "city": place["city"],
        "airport": place["airport"],
        "country": place["country_name"],
        "symbol": place["symbol"],
        "tax_year": place["tax_year"],
        "salary": job.salary,
        "visa_until": month_after(plan.start, plan.opt_months) if on_f1 else None,
        "month": {
            "gross": shown(month["gross"]),
            "taxes": [(name, shown(amount)) for name, amount in month["taxes"]],
            "take_home": shown(month["take_home"]),
            "costs": {name: shown(job.costs[name]) for name in COSTS},
            "left": shown(month["left"]),
        },
    }


if __name__ == "__main__":
    app.run()
