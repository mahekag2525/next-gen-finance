# Next Gen Finance

[![tests](https://github.com/mahekag2525/next-gen-finance/actions/workflows/tests.yml/badge.svg)](https://github.com/mahekag2525/next-gen-finance/actions/workflows/tests.yml)

**[Try it here](https://next-gen-finance-teal.vercel.app)**

It turns out the real number is never in the offer letter. The letter tells you the salary. It doesn't tell you what's left after tax, rent and a student loan, or what happens if you don't get to stay in the country.

So I built something that does. You put in your loan and up to 3 jobs, in any country, and it tells you the month you'd actually be debt-free with each one.

![Next Gen Finance](demo.gif)

> The grey numbers on the page at the start are just examples. I never keep what you type. You can save it in your own browser if you want.

## Why I made this

This started as a class project. We were a team of 5, and our first ideas were a loan payoff plan and a first-job budget. Then we talked to 75 students, and it was never just about loans. 15 of the 54 who had one didn't even know their monthly payment. And a lot of the people with no loans still couldn't tell how much of a salary they'd actually keep. One senior told us, "I can compare salaries, but I can't really compare what my life would look like."

The interviews were the team's work. This app is my own: I planned it, built it with AI coding tools, and tested it. I built it around what those students told us.

I also had my own version of the question. I'm an international student, and everyone talks about getting the job in the US. Nobody really talks about the part after. Does it actually pay off the loan faster than a job back home, or does it just sound better?

## The part nobody tells you

Since 2026, the H-1B visa lottery picks people by pay level, and the level depends on your type of job and the area too, not just how much you earn. The US government expected the lowest level to have about a [15% chance](https://www.govinfo.gov/content/pkg/FR-2025-12-29/html/2025-23853.htm) each year. So you can take the loan, get the good job, do everything right, and still have to leave in 3 years with the loan unpaid.

There are good tools for parts of this. NerdWallet has one for [paying off student loans](https://www.nerdwallet.com/student-loans/learn/student-loan-calculator) and one for [comparing US cities](https://www.nerdwallet.com/cost-of-living-calculator), but they're separate. [Rantavo](https://rantavo.com) and [Wiser Move](https://www.thewisermove.com) compare salaries between countries. I couldn't find one that puts your loan and the visa lottery in the same plan and asks, "okay, but what if I can't stay?"

So this one plays your plan out 1,000 times. The lottery, exchange rates and raises are different every time, and it counts how often you'd still be debt-free.

With the example numbers, a $90,000 job in Chicago pays off a ₹50 lakh loan by April 2033. On paper. In the 1,000 futures, it happens within 5 years only 58% of the time.

And the thing that helps the most isn't a better visa level. It's a roommate. That one change takes 58% to almost 100%.

## What it does

- Works out your taxes in 12 countries: the US, India, UK, Canada (Ontario), Germany, France, Netherlands, Ireland, Spain, Italy, Singapore and the UAE. For anywhere else, you copy the pay before and after tax from a payslip.
- Handles up to 3 loans, and the interest that builds up while you're still studying
- Tells you why one job wins, and what the other one would have to pay to be just as fast
- New to this? Quick questions, one at a time, fill in the page for you. [Try it](https://next-gen-finance-teal.vercel.app/#quick)
- No offer yet? It finds the salary you'd need.
- Lets you test things, like having to leave after 3 years, starting work late, or the rupee getting weaker
- Knows the F-1 rules: 1 or 3 years of OPT, and no Social Security or Medicare tax for your first 5 calendar years
- Changes your rent if you live alone, with a roommate (my estimate, 60% of living alone) or with family, and warns you if the pay won't cover your bills
- Lets you rate family, career and daily life too, because money isn't everything
- Counts money you send home every month
- Saves your plan in your own browser, or gives you a PDF to keep

## How it works

| File | What's in it |
|---|---|
| `data/` | Tax brackets, living costs and exchange rates, in SQL |
| `taxes.py` | Tax rules for each country |
| `engine.py` | Goes month by month: pay, bills, loan, savings |
| `futures.py` | The 1,000 futures |
| `inputs.py` | Checks everything people type |
| `pdf.py` | The PDF |
| `app.py` | The Flask server |
| `public/`, `templates/` | The page, in plain JavaScript with no libraries |

```mermaid
flowchart TB
  page[What you type] --> inputs[inputs.py checks it]
  sql[(SQL data)] --> taxes[taxes.py]
  inputs --> engine[engine.py: if all goes to plan]
  inputs --> futures[futures.py: 1,000 futures]
  taxes --> engine
  taxes --> futures
  engine --> answer[The tickets, the chances and the PDF]
  futures --> answer
```

A few parts I like:

- **There are two calculators, and they check each other.** One is for when everything goes to plan, and one plays the 1,000 futures. If I switch all the luck off, they have to give the same date. They're separate code, so if one is wrong, a test catches it.
- **The 1,000 futures run together.** Each month is one step on NumPy arrays instead of 1,000 separate loops, so a whole request takes about 0.04 seconds in my tests. Tax is worked out at 200 salaries and read off that curve, and a test makes sure it's never more than 0.5% off in any city.
- **The salary search was wrong, and it looked fine.** It's a binary search, so it needs a raise to always leave you with more money. In India it doesn't. ₹50.8 lakh leaves you with a little more than ₹51.5 lakh. In one case it said I'd need ₹52.5 lakh when ₹50.8 lakh was enough. It ran fine and the number looked normal. Now it also checks the salaries just below, and that exact case is a test.
- **Tax is a dot product.** Each bracket adds a small jump in the rate, so the tax is the jumps times the income above each line.
- **Extra payments use a heap.** Spare money goes to the loan with the highest interest first, because that always costs the least.
- **The barcode on each ticket is real.** Every bar is one part of your month: a tax, a cost or what's left.

## What moves the answer

A lot of this is guesses, honestly. So I changed them one at a time to see how much the 58% moves:

| Change | Chance of being debt-free in 5 years |
|---|---|
| Nothing | 58% |
| Live with a roommate | almost 100% |
| Lottery level 2, 3 or 4 | 75%, 89%, 96% |
| No STEM degree, so 1 try and not 3 | 15% |
| Start work 3 months late | 39% |
| Lottery chance is really 12%, or 20% | 53%, or 64% |
| Exchange rates never move | 49% |
| Exchange rates move twice as much | 65% |

With 1,000 futures, the number can be off by about 3 points just by luck. 100,000 futures gave 59% and took about 1.2 seconds. My guesses matter more than that, so I kept it fast.

## Why I built it this way

- **Why Flask?** It's one page and two API routes. A bigger framework would mostly be empty folders.
- **Why SQL files and not a database server?** The data is small and only I change it. It loads into memory, and every change shows up in git.
- **Why do you get the same answer every time?** The 1,000 futures start from a fixed seed. So if the number changes, it's because you changed something, not because of luck.
- **What if 100,000 people used it?** Nothing is saved between requests, so I could run more copies of it side by side. The futures are the slow part, so I'd save the answers for plans people ask for a lot.
- **Why save nothing?** People type in their debt and their salary. If I don't keep it, I can't leak it. The save button only keeps it in your own browser.

## Run it

```
pip install -r requirements.txt
python -m flask run
```

Then open http://127.0.0.1:5000

To run the tests, including the ones that click through the site in a real browser:

```
pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest
```

## Where the numbers come from

Every source is in [DATA.md](DATA.md), with the year it's for and whether it's official or my own guess.

## What it can't tell you

I don't have a neat promise here. You pick the lottery level yourself, so if that's wrong, the chance is wrong too. Getting picked in the lottery isn't a visa. Your employer still has to apply and get approved. You can say yours won't sponsor you, but if they do, this assumes it gets approved. It doesn't know if you'll lose your job. Both of those make the real chances lower.

It also leaves out stock, retirement matching and tax refunds. Taxes and prices stay the same every year, and in real life they won't. If you run short of money, it doesn't charge you interest for borrowing to cover it. And some US states are missing, because I couldn't check their rules.

So it's an estimate, not tax or visa advice. But it's a better place to start than just the salary.

## What I want to do next

- Work out the lottery level from the job title and city, so you don't have to look it up
- Use the real lottery results once they're out, instead of the government's estimate
- Add losing your job, and the days you get to find a new one: 90 on OPT, 150 in total with the STEM extension
- Watch other students use it without me explaining anything, and fix what confuses them

## License

© 2026 Mahek Agarwal. You can read the code and run it to try it out. If you want to use any of it, [ask me first](LICENSE). The fonts in this repo are Tinos, Geologica and Yatra One, and their licenses are in `public/fonts/LICENSES.txt`.
