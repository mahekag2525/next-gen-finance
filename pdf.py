"""The "Download my plan" file."""

from fpdf import FPDF

TEAL, MARIGOLD, BURGUNDY, GREY = (4, 51, 58), (245, 166, 20), (107, 16, 41), (90, 104, 108)
BANDS = [MARIGOLD, BURGUNDY, (18, 104, 106)]
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
COST_NAMES = {"rent": "Rent", "food": "Food", "transport": "Transport", "health": "Health", "other": "Other",
              "sent_home": "Sent home"}


def plain(text):
    """The built-in PDF fonts only know Latin letters, so anything else becomes a question mark."""
    return str(text).encode("latin-1", "replace").decode("latin-1")


def percent(share):
    """0% and 100% would sound certain, and nothing here is."""
    return "under 1%" if share < 0.01 else "over 99%" if share > 0.99 else f"{share:.0%}"


def when(date):
    return "Not at this pace" if date is None else f"{MONTHS[date[1] - 1]} {date[0]}"


def make_pdf(result):
    currency = result["show"]["currency"]

    def money(amount):
        return f"{'-' if round(amount) < 0 else ''}{currency} {abs(round(amount)):,}"

    pdf = FPDF(format="A4")
    pdf.set_title("My debt-free plan")
    pdf.set_auto_page_break(True, 16)
    pdf.add_page()

    pdf.set_fill_color(*TEAL)
    pdf.rect(0, 0, 210, 34, "F")
    pdf.set_xy(14, 10)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(*MARIGOLD)
    pdf.cell(0, 9, "My debt-free plan", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(255)
    if result["has_debt"]:
        line = (f"I borrow {money(result['borrowed'])} and owe {money(result['owed'])} when I finish in "
                f"{when(result['start'])}. {result['extra_pct']:g}% of my spare money goes to the loan.")
    else:
        line = f"I finish in {when(result['start'])} with no loan."
    pdf.cell(0, 6, plain(line))
    pdf.set_y(42)

    for job, band in zip(result["jobs"], BANDS):
        ticket(pdf, job, band, result, money)

    leave = result["leave"]
    if leave:
        names = [job["city"] for job in result["jobs"]]
        years = f"{leave['years']} year{'s' if leave['years'] > 1 else ''}"
        text = f"If I work in {names[leave['from']]} for {years} and then move to {names[leave['to']]}: "
        text += (f"debt-free {when(leave['date'])}, " if result["has_debt"] else "")
        text += f"with {money(leave['worth'][5])} after 5 years."
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*BURGUNDY)
        pdf.multi_cell(0, 5, plain(text), new_x="LMARGIN", new_y="NEXT")

    if result["futures"]:
        years = result["goal_years"]
        chances = ", ".join(f"{job['city']} {percent(future['by_year'][years - 1])}"
                            for job, future in zip(result["jobs"], result["futures"]["jobs"]))
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*TEAL)
        pdf.multi_cell(0, 5, plain(f"Chance of being debt-free within {years} year{'s' if years > 1 else ''}, from 1,000 "
                                   f"possible futures: {chances}. {left_out(result)}"), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(3)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(*GREY)
    tax_years = ", ".join(dict.fromkeys(f"{job['country']} ({job['tax_year']})" for job in result["jobs"]))
    pdf.multi_cell(0, 4, plain(
        f"Tax years used: {tax_years}. Exchange rates are from the European Central Bank for 23 December 2026. "
        "This is an estimate, not tax, visa or financial advice, and all of these change. "
        "Made with Next Gen Finance by Mahek Agarwal."))
    return bytes(pdf.output())


def left_out(result):
    """The same warning the page shows next to every chance."""
    stays = any(job["visa_until"] and not future["visa"]
                for job, future in zip(result["jobs"], result["futures"]["jobs"]))
    return "This assumes you get to stay in the US." if stays else "Layoffs and refused visas aren't counted."


def ticket(pdf, job, band, result, money):
    month = job["month"]
    rows = [("Pay before tax", month["gross"])]
    rows += [(name, -amount) for name, amount in month["taxes"]]
    rows += [(COST_NAMES[name], -amount) for name, amount in month["costs"].items() if amount]
    rows.append(("Left every month", month["left"]))
    height = 27 + 5 * ((len(rows) + 1) // 2) + 6
    if pdf.get_y() + height > 280:
        pdf.add_page()
    top = pdf.get_y()

    pdf.set_draw_color(200, 212, 212)
    pdf.rect(12, top, 186, height)
    pdf.set_fill_color(*band)
    pdf.rect(12, top, 4, height, "F")

    pdf.set_xy(20, top + 4)
    pdf.set_text_color(*TEAL)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(100, 7, plain(f"{job['city']}, {job['country']}" if job["city"] != job["country"] else job["city"]))
    pdf.set_xy(20, top + 11)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*GREY)
    pdf.cell(100, 5, f"Salary {money(month['gross'] * 12)} a year, bonus included")

    pdf.set_xy(130, top + 4)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(*BURGUNDY)
    if result["has_debt"]:
        pdf.cell(64, 7, when(job["date"]), align="R")
        pdf.set_xy(110, top + 11)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*GREY)
        text = f"debt-free, {money(job['interest'])} interest in total" if job["date"] else "after 30 years"
        pdf.cell(84, 5, text, align="R")
    else:
        pdf.cell(64, 7, money(job["worth"][5]), align="R")
        pdf.set_xy(110, top + 11)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*GREY)
        pdf.cell(84, 5, "saved after 5 years", align="R")

    pdf.set_font("Helvetica", "", 9)
    half = (len(rows) + 1) // 2
    for i, (name, amount) in enumerate(rows):
        column, row = divmod(i, half)
        pdf.set_xy(20 + column * 90, top + 21 + row * 5)
        pdf.set_text_color(*(TEAL if name in ("Pay before tax", "Left every month") else GREY))
        pdf.cell(48, 5, plain(name))
        pdf.cell(32, 5, money(amount), align="R")
    pdf.set_xy(20, top + height - 7)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(*GREY)
    word = "Saved minus debt" if result["has_debt"] else "Saved"
    pdf.cell(170, 5, f"One month in the first year. {word}: " + ",  ".join(
        f"year {year}: {money(job['worth'][year])}" for year in (1, 3, 5)))
    pdf.set_y(top + height + 5)
