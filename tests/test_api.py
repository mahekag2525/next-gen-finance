import copy

import pytest

from app import app

RATINGS = {"family": 3, "career": 3, "lifestyle": 3}
EXTRAS = {"yearly_bonus": 0, "signing_bonus": 0, "raise_pct": 3, "moving": 0, "ratings": RATINGS}
GOOD = {
    "jobs": [
        {"country": "US", "city": "chicago", "salary": 90_000, **EXTRAS,
         "costs": {"rent": 1780, "food": 915, "transport": 140, "health": 140, "other": 230}},
        {"country": "IN", "city": "bengaluru", "salary": 2_000_000, **EXTRAS,
         "costs": {"rent": 0, "food": 23_400, "transport": 9_000, "health": 0, "other": 5_300}},
    ],
    "loans": [{"country": "IN", "borrowed": 6_000_000, "rate_pct": 10, "study_years": 4,
               "grace_months": 6, "repay_years": 10}],
    "finish": {"year": 2029, "month": 5}, "visa": "f1_india", "first_year": 2025, "show": "US",
    "extra_pct": 50, "goal_years": 5, "what_if": {}, "leave": {"from": 0, "years": 3, "to": 1},
    "weights": {"money": 3, "family": 3, "career": 3, "lifestyle": 3},
}


@pytest.fixture
def client():
    return app.test_client()


@pytest.fixture
def body():
    return copy.deepcopy(GOOD)


def result(client, body):
    answer = client.post("/api/compare", json=body)
    assert answer.status_code == 200, answer.get_json()
    return answer.get_json()


def test_home_page_has_the_places_and_the_safety_headers(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "Bengaluru" in page.get_data(as_text=True)
    assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]


def test_compare(client, body):
    answer = result(client, body)
    chicago, bengaluru = answer["jobs"]
    assert answer["owed"] == pytest.approx(answer["borrowed"] * 1.25)  # 2.5 years of 10% interest
    assert chicago["debt_free"] < answer["leave"]["debt_free"] < bengaluru["debt_free"]
    assert chicago["visa_until"] == [2032, 5] and bengaluru["visa_until"] is None
    month = chicago["month"]
    left = month["gross"] - sum(a for _, a in month["taxes"]) - sum(month["costs"].values())
    assert left == pytest.approx(month["left"])


def test_what_if_makes_things_later(client, body):
    before = result(client, body)["jobs"][0]
    body["what_if"] = {"late_months": 3, "rate_up": 2, "salary_pct": -10, "currency_pct": 0}
    after = result(client, body)["jobs"][0]
    assert after["debt_free_before"] == before["debt_free"] < after["debt_free"]


def test_a_weaker_rupee_helps_in_dollars_but_changes_nothing_in_india(client, body):
    before = result(client, body)["jobs"]
    body["what_if"] = {"currency_pct": 10}
    after = result(client, body)["jobs"]
    assert after[0]["debt_free"] < before[0]["debt_free"]
    assert after[1]["debt_free"] == before[1]["debt_free"]


def test_no_offer_yet_uses_the_salary_you_need(client, body):
    body["jobs"][0] = {**body["jobs"][0], "no_offer": True, "salary": None}
    job = result(client, body)["jobs"][0]
    assert job["salary"] == job["needed"]
    assert job["debt_free"] <= 60


def test_no_loan_still_works(client, body):
    body["loans"] = []
    answer = result(client, body)
    assert not answer["has_debt"] and answer["jobs"][0]["needed"] is None


def test_another_country_from_a_payslip(client, body):
    body["jobs"].append({"country": "other", "name": "Japan", "currency": "jpy", "per_usd": 150,
                         "payslip_before": 300_000, "payslip_after": 240_000, "salary": 5_000_000, **EXTRAS,
                         "costs": {"rent": 90_000, "food": 60_000, "transport": 10_000, "health": 0, "other": 30_000}})
    job = result(client, body)["jobs"][2]
    assert job["month"]["take_home"] == pytest.approx(5_000_000 / 12 * 0.8 / 150)


@pytest.mark.parametrize("loans", [GOOD["loans"], []])
def test_download_is_a_pdf(client, body, loans):
    body["loans"] = loans
    body["jobs"][1] = {**body["jobs"][1], "country": "other", "name": "日本 <b>", "currency": "JPY",
                       "per_usd": 150, "payslip_before": 3, "payslip_after": 2}
    file = client.post("/api/plan.pdf", json=body)
    assert file.status_code == 200 and file.data.startswith(b"%PDF")


def change(body, path, value):
    *parents, last = path
    for key in parents:
        body = body[key]
    body[last] = value


@pytest.mark.parametrize("path, value", [
    (["jobs"], []), (["jobs"], [1, 2]), (["jobs"], [GOOD["jobs"][0]] * 4), (["jobs", 0, "country"], "XX"),
    (["jobs", 0, "city"], "bengaluru"), (["jobs", 0, "city"], "' OR 1=1 --"), (["jobs", 0, "salary"], -5),
    (["jobs", 0, "salary"], True), (["jobs", 0, "salary"], "lots"), (["jobs", 0, "salary"], 10**9),
    (["jobs", 0, "costs", "rent"], None), (["jobs", 0, "costs"], []), (["jobs", 0, "ratings"], None),
    (["visa"], "wizard"), (["visa"], ["resident"]), (["first_year"], None), (["show"], "XX"),
    (["loans"], [GOOD["loans"][0]] * 4), (["loans", 0, "repay_years"], 0), (["loans", 0, "rate_pct"], 99),
    (["loans", 0, "country"], None), (["finish", "month"], 13), (["finish", "month"], 1.5),
    (["leave"], {"from": 0, "to": 0, "years": 1}), (["leave"], {"from": 0, "to": 5, "years": 1}),
    (["leave"], "home"), (["weights", "money"], 99), (["extra_pct"], 101), (["what_if"], {"late_months": 99}),
])
def test_bad_input_gets_a_clear_message(client, body, path, value):
    change(body, path, value)
    for url in ("/api/compare", "/api/plan.pdf"):
        answer = client.post(url, json=body)
        assert answer.status_code == 400, answer.data[:200]
        assert answer.get_json()["error"]


def test_nan_and_huge_requests_are_rejected(client, body):
    body["extra_pct"] = float("nan")
    assert client.post("/api/compare", json=body).status_code == 400
    answer = client.post("/api/compare", data=b"x" * 30_000, content_type="application/json")
    assert answer.status_code in (400, 413)


def test_match_is_the_salary_that_ties_with_the_best_job(client, body):
    body["leave"] = None
    chicago, bengaluru = result(client, body)["jobs"]
    assert chicago["match"] is None
    body["jobs"][1]["salary"] = bengaluru["match"]
    chicago, bengaluru = result(client, body)["jobs"]
    assert bengaluru["debt_free"] <= chicago["debt_free"]


def test_futures(client, body):
    chicago, bengaluru = result(client, body)["futures"]["jobs"]
    for job in (chicago, bengaluru):
        assert job["by_year"] == sorted(job["by_year"])  # the chance can only go up with time
        assert 0 <= job["by_year"][0] and job["by_year"][-1] <= 1
    assert chicago["visa"]["if_picked"] < chicago["visa"]["if_not"]
    assert bengaluru["visa"] is None


def test_better_pay_level_means_better_chances(client, body):
    chances = []
    for level in (0, 1, 2, 3, 4):  # 0 means your employer won't sponsor you
        body["jobs"][0]["wage_level"] = level
        chances.append(result(client, body)["futures"]["jobs"][0]["visa"]["picked"])
    assert chances == sorted(chances) and chances[0] == 0 < chances[1] < chances[-1]


def test_no_visa_part_for_residents_or_without_a_job_abroad(client, body):
    body["visa"] = "resident"
    assert result(client, body)["futures"]["jobs"][0]["visa"] is None
    body["visa"], body["leave"] = "f1_india", None
    body["jobs"] = body["jobs"][:1]
    assert result(client, body)["futures"]["jobs"][0]["visa"] is None


def test_no_futures_without_a_loan(client, body):
    body["loans"] = []
    assert result(client, body)["futures"] is None


def test_adding_a_job_does_not_change_the_others(client, body):
    before = result(client, body)["futures"]["jobs"]
    london = {"country": "GB", "city": "london", "salary": 38_000}
    body["jobs"].append({**body["jobs"][0], **london})
    assert result(client, body)["futures"]["jobs"][:2] == before


def test_each_us_job_has_its_own_pay_level(client, body):
    body["jobs"].append({**body["jobs"][0], "wage_level": 4})
    entry, _, top = result(client, body)["futures"]["jobs"]
    assert entry["visa"]["picked"] < top["visa"]["picked"]


def test_without_a_stem_degree_you_have_one_year(client, body):
    stem = result(client, body)
    body["stem"] = False
    other = result(client, body)
    assert (stem["futures"]["tries"], other["futures"]["tries"]) == (3, 1)
    assert (stem["jobs"][0]["visa_until"], other["jobs"][0]["visa_until"]) == ([2032, 5], [2030, 5])
    assert other["futures"]["jobs"][0]["by_year"][4] < stem["futures"]["jobs"][0]["by_year"][4]


def test_years_are_written_like_years(client, body):
    body["finish"]["year"] = 202
    answer = client.post("/api/compare", json=body)
    assert answer.get_json()["error"] == "The year you finish has to be between 2025 and 2040."
