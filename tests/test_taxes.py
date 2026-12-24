"""The expected answers were published by other people, so they check our numbers, not just our code."""

import pytest

import db
from taxes import bracket_tax, taxes_for


@pytest.fixture(scope="module")
def place():
    conn = db.connect()
    return lambda country, city: db.get_place(conn, country, city)


def tax(salary, place, **options):
    return dict(taxes_for(salary, place, **options))


def take_home(salary, place):
    return salary - sum(tax(salary, place).values())


def test_brackets_tax_each_slice_at_its_own_rate():
    brackets = [(0, 0.10), (100, 0.20)]
    assert bracket_tax(100, brackets) == pytest.approx(10)
    assert bracket_tax(150, brackets) == pytest.approx(20)
    assert bracket_tax(0, brackets) == 0


def test_us_federal_tax_2027(place):
    # Associated Press, Nov 2026: a single person earning $60,000 owes $4,952 for 2027
    assert tax(60_000, place("US", "austin"))["Federal income tax"] == pytest.approx(4952, abs=1)


@pytest.mark.parametrize("salary, expected", [(75_000, 3453), (100_000, 4861), (180_000, 10148)])
def test_new_york_state_tax(place, salary, expected):
    # New York's own rate table rounds at every step, so allow $2
    assert tax(salary, place("US", "new-york"))["State income tax"] == pytest.approx(expected, abs=2)


def test_new_york_city_tax(place):
    assert tax(100_000, place("US", "new-york"))["City income tax"] == pytest.approx(3441, abs=1)


def test_philadelphia_wage_tax_is_on_the_whole_salary(place):
    assert tax(100_000, place("US", "philadelphia"))["City income tax"] == pytest.approx(3735)


def test_india(place):
    mumbai = place("IN", "mumbai")
    # Tata Capital's worked example for 15 lakh: 93,750 tax + 3,750 cess
    assert tax(1_500_000, mumbai)["Income tax and cess"] == pytest.approx(97_500)
    assert tax(1_275_000, mumbai)["Income tax and cess"] == 0
    # 10,000 over the limit costs 10,000 plus cess
    assert tax(1_285_000, mumbai)["Income tax and cess"] == pytest.approx(10_400)
    # By hand, 60 lakh taxable: 3 lakh + 30% of 36 lakh, then 10% surcharge and 4% cess
    assert tax(6_075_000, mumbai)["Income tax and cess"] == pytest.approx(1_380_000 * 1.10 * 1.04)


def test_uk(place):
    lines = tax(50_000, place("GB", "london"))
    assert lines["Income tax"] == pytest.approx(7486)
    assert lines["National Insurance"] == pytest.approx(2994.40)
    # calckit.co.uk, after losing the tax-free allowance
    assert tax(140_000, place("GB", "london"))["Income tax"] == pytest.approx(49_203, abs=1)


def test_ontario(place):
    # yieldmaple.com: federal 8,259 and take-home 56,926
    assert tax(75_000, place("CA", "toronto"))["Federal income tax"] == pytest.approx(8259, abs=1)
    assert take_home(75_000, place("CA", "toronto")) == pytest.approx(56_926, abs=2)


def test_singapore(place):
    # The tax office's own table: $3,350 on $80,000, after $1,000 of relief
    assert tax(81_000, place("SG", "singapore"))["Income tax"] == pytest.approx(3350)


def test_uae_has_no_income_tax(place):
    assert tax(300_000, place("AE", "dubai")) == {}


@pytest.mark.parametrize("country, city, salary, expected", [
    ("DE", "berlin", 60_000, 37_561),     # grossnetsalary.com and tools.suddl.com
    ("FR", "paris", 45_000, 32_554),      # baseutils.com and taxravens.com
    ("NL", "amsterdam", 50_000, 39_140),  # uksalary.co.uk
    ("IE", "dublin", 50_000, 40_339),     # calculatorhub.com, 2027
    ("ES", "madrid", 35_000, 26_827),     # netosueldo.es
    ("ES", "barcelona", 35_000, 26_317),  # netosueldo.es, Catalonia
    ("IT", "milan", 35_000, 26_032),      # calcolatorelordonetto.it
])
def test_europe_take_home(place, country, city, salary, expected):
    assert take_home(salary, place(country, city)) == pytest.approx(expected, abs=2)


def test_german_solidarity_tax(place):
    # tools.suddl.com: 345 euros a year at a 100,000 salary
    income_tax = tax(100_000, place("DE", "berlin"))["Income tax"]
    assert income_tax == pytest.approx(0.42 * 81_866.12 - 11_135.63 + 345, abs=2)


def test_f1_students_skip_social_security_for_five_calendar_years(place):
    austin = place("US", "austin")
    came_2025 = {"visa": "f1_india", "first_year": 2025}
    assert "Social Security" not in tax(90_000, austin, year=2029, **came_2025)
    assert "Social Security" in tax(90_000, austin, year=2030, **came_2025)


def test_only_f1_students_from_india_keep_the_standard_deduction(place):
    austin = place("US", "austin")
    india = tax(60_000, austin, visa="f1_india", first_year=2025, year=2027)["Federal income tax"]
    other = tax(60_000, austin, visa="f1_other", first_year=2025, year=2027)["Federal income tax"]
    assert india == pytest.approx(4952, abs=1)
    assert other > india


def test_a_payslip_gives_the_rate_for_any_other_country():
    assert tax(1_000, {"country": "other", "payslip_rate": 0.3}) == {"Tax": pytest.approx(300)}


def test_a_raise_leaves_you_more_everywhere():
    """The salary search is a binary search, which only works if this is true."""
    conn = db.connect()
    # Known dips, as a share of the salary step where they happen. India: 4% cess just above a
    # limit. Italy: a 65 euro credit that stops at 35,000.
    allowed = {"IN": 8_000, "IT": 90}
    for city in db.list_cities(conn):
        place = db.get_place(conn, city["country"], city["id"])
        if city["id"] in ("de-other", "fr-other", "nl-other", "ie-other"):
            continue  # the same rules as the city above them
        worst, best = 0, 0
        for salary in range(place["step"], place["max_salary"] + 1, place["step"]):
            kept = take_home(salary, place)
            best = max(best, kept)
            worst = max(worst, best - kept)
        assert worst <= allowed.get(city["country"], 0.01), (city["id"], worst)
