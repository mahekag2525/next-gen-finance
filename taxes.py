"""Tax on a yearly salary in each country, for one person with one job.

Every function returns [(name, amount for the year), ...]. Brackets and flat rates come from the
database. What's here is the part of each country's rules that doesn't fit in a table.
"""


def bracket_tax(income, brackets):
    """Tax each slice of income at its own rate. brackets is [(floor, rate), ...], lowest first.

    This is a dot product. Going from 10% to 12% at $12,800 is the same as paying 10% on
    everything plus an extra 2% on the part above $12,800, so the tax is
        [rate jumps] . [income above each floor]
    """
    jumps = [rate - before for (_, rate), (_, before) in zip(brackets, [(0, 0), *brackets])]
    above = [max(income - floor, 0) for floor, _ in brackets]
    return sum(j * a for j, a in zip(jumps, above))


def payroll_taxes(salary, place, skip_fica=False):
    """Flat taxes on wages. Rows with the same name are added together."""
    totals = {}
    for tax in place["payroll"]:
        if skip_fica and tax["is_fica"]:
            continue
        top = salary if tax["wage_cap"] is None else min(salary, tax["wage_cap"])
        amount = max(top - tax["wage_floor"], 0) * tax["rate"]
        if amount:
            totals[tax["name"]] = totals.get(tax["name"], 0) + amount
    return totals


def slide(value, start, end, high, low):
    """Go in a straight line from high (at start) to low (at end), and stay flat outside."""
    share = min(max((value - start) / (end - start), 0), 1)
    return high + (low - high) * share


# United States (2027)

FEDERAL_DEDUCTION = 16_600


def united_states(salary, place, visa="resident", first_year=None, year=2027):
    """visa is 'resident', 'f1_india' or 'f1_other'. first_year is when they came on the F-1.

    F-1 students are nonresidents for tax for 5 calendar years. In that time they skip Social
    Security and Medicare, but only students from India get the standard deduction (tax treaty).
    """
    nonresident = visa != "resident" and first_year is not None and year < first_year + 5
    deduction = 0 if nonresident and visa != "f1_india" else FEDERAL_DEDUCTION
    lines = [("Federal income tax", bracket_tax(max(salary - deduction, 0), place["brackets"]))]

    taxable = max(salary - place["state_deduction"], 0)
    if place["region_brackets"]:
        state = bracket_tax(taxable, place["region_brackets"])
        if place["state"] == "NY":
            state += new_york_recapture(salary, taxable, state)
        lines.append(("State income tax", max(state - place["state_credit"], 0)))
    if place["city_brackets"]:
        lines.append(("City income tax", bracket_tax(taxable, place["city_brackets"])))
    return [*lines, *payroll_taxes(salary, place, skip_fica=nonresident).items()]


def new_york_recapture(income, taxable, tax):
    """New York slowly takes back its low brackets above $107,650, until everything is taxed at 5.9%.

    Another step like this starts at $215,400. We leave that one out, so salaries that grow far
    past $220,000 come out a little too high.
    """
    if taxable > 215_400:
        return max(215_400 * 0.059 - 12_141, 0)
    return (taxable * 0.059 - tax) * slide(income, 107_650, 157_650, 0, 1)


# India, new tax regime (2026-27)

def india(salary, place, **_):
    taxable = max(salary - 75_000, 0)  # standard deduction
    tax = bracket_tax(taxable, place["brackets"])
    if taxable <= 1_200_000:
        tax = 0  # section 87A rebate
    else:
        # Just above 12 lakh you never pay more tax than the amount you went over by.
        tax = min(tax, taxable - 1_200_000)
    tax += india_surcharge(taxable, tax, place)
    return [("Income tax and cess", tax * 1.04)]


def india_surcharge(taxable, tax, place):
    """10% extra tax above 50 lakh, 15% above 1 crore and 25% above 2 crore.

    The same idea as above: crossing a line never costs more than you went over it by.
    """
    for line, rate, rate_below in [(20_000_000, 0.25, 0.15), (10_000_000, 0.15, 0.10), (5_000_000, 0.10, 0)]:
        if taxable > line:
            most = bracket_tax(line, place["brackets"]) * (1 + rate_below) + (taxable - line)
            return min(tax * (1 + rate), most) - tax
    return 0


# United Kingdom, England (2026-27)

def united_kingdom(salary, place, **_):
    # You lose £1 of the tax-free allowance for every £2 you earn over £100,000.
    allowance = slide(salary, 100_000, 125_140, 12_570, 0)
    tax = bracket_tax(max(salary - allowance, 0), place["brackets"])
    return [("Income tax", tax), *payroll_taxes(salary, place).items()]


# Canada, Ontario (2026)

def canada(salary, place, **_):
    payroll = payroll_taxes(salary, place)
    cpp_wages = max(min(salary, 74_600) - 3_500, 0)
    base_cpp = cpp_wages * 0.0495
    extra_cpp = cpp_wages * 0.01 + max(min(salary, 85_000) - 74_600, 0) * 0.04
    credits = base_cpp + payroll.get("Employment insurance", 0)

    taxable = max(salary - extra_cpp, 0)
    basic = slide(taxable, 181_440, 258_482, 16_452, 14_829)
    federal = bracket_tax(taxable, place["brackets"]) - 0.14 * (basic + 1_501 + credits)

    ontario = max(bracket_tax(taxable, place["region_brackets"]) - 0.0505 * (12_989 + credits), 0)
    ontario += 0.20 * max(ontario - 5_818, 0) + 0.36 * max(ontario - 7_446, 0)
    ontario += ontario_health_premium(taxable)
    return [("Federal income tax", max(federal, 0)), ("Ontario income tax", ontario), *payroll.items()]


def ontario_health_premium(taxable):
    """Goes from $0 to $900 in steps. Each step is phased in, so a small raise never costs you money."""
    steps = [(20_000, 0, 300, 0.06), (36_000, 300, 450, 0.06), (48_000, 450, 600, 0.25),
             (72_000, 600, 750, 0.25), (200_000, 750, 900, 0.25)]
    premium = 0
    for floor, low, high, rate in steps:
        if taxable > floor:
            premium = min(low + (taxable - floor) * rate, high)
    return premium


# Singapore, on a work pass, so no CPF (2026)

def singapore(salary, place, **_):
    return [("Income tax", bracket_tax(max(salary - 1_000, 0), place["brackets"]))]


def no_income_tax(salary, place, **_):
    return []


# Germany, tax class I, no children, no church tax (2026)

def germany(salary, place, **_):
    social = payroll_taxes(salary, place)
    pension = min(salary, 101_400) * 0.093
    health = min(salary, 69_750) * 0.1085  # the part of health and care that lowers your tax
    taxable = max(salary - 1_230 - 36 - pension - health, 0)

    # Germany uses a smooth formula, not brackets (section 32a EStG).
    if taxable <= 12_348:
        tax = 0
    elif taxable <= 17_799:
        y = (taxable - 12_348) / 10_000
        tax = (914.51 * y + 1_400) * y
    elif taxable <= 69_878:
        z = (taxable - 17_799) / 10_000
        tax = (173.10 * z + 2_397) * z + 1_034.87
    elif taxable <= 277_825:
        tax = 0.42 * taxable - 11_135.63
    else:
        tax = 0.45 * taxable - 19_470.38
    solidarity = min(0.055 * tax, 0.119 * max(tax - 20_350, 0))
    return [("Income tax", tax + solidarity), *social.items()]


# France, one person (2026)

def france(salary, place, **_):
    social = payroll_taxes(salary, place)
    # Part of the social charges lowers your taxable income, then 10% comes off for work costs.
    after_social = salary - social.get("Pension", 0) - salary * 0.9825 * 0.068
    taxable = after_social - min(after_social * 0.10, 14_555)
    tax = bracket_tax(taxable, place["brackets"])
    if tax <= 1_982:
        tax = max(tax - (897 - 0.4525 * tax), 0)  # a discount for small tax bills
    return [("Income tax", tax), *social.items()]


# Netherlands (2026)

def netherlands(salary, place, **_):
    general = slide(salary, 29_736, 78_426, 3_115, 0)
    if salary <= 11_965:
        labour = 0.08324 * salary
    elif salary <= 25_845:
        labour = 996 + 0.31009 * (salary - 11_965)
    elif salary <= 45_592:
        labour = 5_300 + 0.0195 * (salary - 25_845)
    else:
        labour = max(5_685 - 0.0651 * (salary - 45_592), 0)
    return [("Income tax", max(bracket_tax(salary, place["brackets"]) - general - labour, 0))]


# Ireland, one person (2027)

def ireland(salary, place, **_):
    credits = 2_125 + 2_125  # personal and employee
    return [
        ("Income tax", max(bracket_tax(salary, place["brackets"]) - credits, 0)),
        ("USC", bracket_tax(salary, place["region_brackets"]) if salary > 13_000 else 0),
        *payroll_taxes(salary, place).items(),
    ]


# Spain, Madrid or Catalonia (2026)

def spain(salary, place, **_):
    social = payroll_taxes(salary, place)
    net = salary - sum(social.values())
    # An extra deduction for low salaries
    if net <= 14_852:
        reduction = 7_302
    elif net <= 17_673.52:
        reduction = 7_302 - 1.75 * (net - 14_852)
    else:
        reduction = max(2_364.34 - 1.14 * (net - 17_673.52), 0)
    taxable = max(net - 2_000 - reduction, 0)

    personal = 5_956.65 if place["id"] == "madrid" else 5_550
    state = bracket_tax(taxable, place["brackets"]) - bracket_tax(5_550, place["brackets"])
    region = bracket_tax(taxable, place["city_brackets"]) - bracket_tax(personal, place["city_brackets"])
    return [("Income tax", max(state, 0) + max(region, 0)), *social.items()]


# Italy, Milan (2026)

def italy(salary, place, **_):
    social = payroll_taxes(salary, place)
    taxable = salary - sum(social.values())

    if taxable <= 15_000:
        credit = 1_955
    elif taxable <= 28_000:
        credit = 1_910 + 1_190 * (28_000 - taxable) / 13_000
    else:
        credit = 1_910 * max(50_000 - taxable, 0) / 22_000
    if 25_000 < taxable <= 35_000:
        credit += 65
    if taxable > 20_000:
        credit += slide(taxable, 32_000, 40_000, 1_000, 0)

    tax = max(bracket_tax(taxable, place["brackets"]) - credit, 0)
    return [("Income tax", tax), ("Regional and city tax", bracket_tax(taxable, place["city_brackets"])),
            *social.items()]


RULES = {
    "US": united_states, "IN": india, "GB": united_kingdom, "CA": canada, "SG": singapore,
    "AE": no_income_tax, "DE": germany, "FR": france, "NL": netherlands, "IE": ireland,
    "ES": spain, "IT": italy,
}


def taxes_for(salary, place, **us_options):
    """Tax for the year. Places from "another country" carry a rate worked out from a payslip."""
    if place["country"] == "other":
        return [("Tax", salary * place["payslip_rate"])]
    return RULES[place["country"]](salary, place, **us_options)
