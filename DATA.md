# Where every number comes from

All of it was last checked on 24 December 2026. "Official" means a government or central bank page. "Other" means a guide, a company or a calculator, so it's a weaker source.

Nothing here updates by itself. Tax rules need a check every January (April for the UK and India), and exchange rates and rents once a year.

## Taxes

| Place | Rules for | Source | Kind |
|---|---|---|---|
| US federal | 2027 | [IRS](https://www.irs.gov/newsroom/irs-releases-tax-inflation-adjustments-for-tax-year-2027-taxpayers-continue-to-benefit-from-the-working-families-tax-cuts) | Official |
| US, F-1 students | | [IRS](https://www.irs.gov/individuals/international-taxpayers/foreign-student-liability-for-social-security-and-medicare-taxes) | Official |
| US states | 2026 | [Tax Foundation](https://taxfoundation.org/data/all/state/state-income-tax-rates-2026/). California's brackets are still 2025 | Other |
| India, new regime | 2026-27 | [Union Budget memorandum](https://www.indiabudget.gov.in/doc/memo.pdf) for the rates, surcharge and cess | Official |
| India, rebate and standard deduction | 2026-27 | [Government of India press release](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2098406) from the 2025 budget. The 2026 budget memorandum says rates didn't change | Official |
| UK | 2026-27 | [GOV.UK](https://www.gov.uk/income-tax-rates) | Official |
| Canada, Ontario | 2026 | [CRA](https://www.canada.ca/en/revenue-agency/services/forms-publications/payroll/t4032-payroll-deductions-tables/t4032on-jan/t4032on-january-general-information.html) | Official |
| Singapore | 2026 | [IRAS](https://www.iras.gov.sg/taxes/individual-income-tax/basics-of-individual-income-tax/tax-residency-and-tax-rates/individual-income-tax-rates) | Official |
| Germany | 2026 | [Income tax law, section 32a](https://www.gesetze-im-internet.de/estg/__32a.html) | Official |
| France | 2026 | [Service Public](https://www.service-public.gouv.fr/particuliers/vosdroits/F1419?lang=fr) | Official |
| Netherlands | 2026 | [Belastingdienst](https://www.belastingdienst.nl/wps/wcm/connect/nl/voorlopige-aanslag/content/voorlopige-aanslag-tarieven-en-heffingskortingen) | Official |
| Ireland | 2027 | [KPMG on Budget 2027](https://kpmg.com/ie/en/insights/tax/budget-2027/tax-rates-and-credits.html) | Other |
| Italy, Milan | 2026 | [Informazione Fiscale](https://www.informazionefiscale.it/IRPEF-scaglioni-aliquote-calcolo) | Other |
| Spain, Madrid and Catalonia | 2026 | Salary calculators, named in `tests/test_taxes.py` | Other |
| UAE | 2026 | No income tax on salaries | |

The links are for income tax. Pension, health and other payroll charges in Europe come from salary guides. For every country, the tests compare a full salary with an answer somebody else published.

## Everything else

| What | Source | Kind |
|---|---|---|
| Exchange rates | [European Central Bank](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html), 23 December 2026, turned into dollars. The dirham is fixed at 3.6725 | Official |
| US rent | HUD Fair Market Rent for 2027, one bedroom | Official |
| US food, transport and the rest | About $1,200 a month, moved up or down with BEA's regional prices. The split into food, transport and other is mine | My estimate |
| US health insurance | $1,672 a year for one person, from [KFF's 2026 survey](https://kff.org/ehbs) of employers | Other |
| Costs outside the US | [livingcost.org](https://livingcost.org) and [Numbeo](https://www.numbeo.com), where people send in prices. The split is mine | Other |
| Rent with a roommate | 60% of living alone. Half of a two-bedroom costs 56% as much in Chicago, 59% in Houston and 62% in Los Angeles, from the same HUD rents. Outside the US it's a guess | My estimate |
| Days without a job on OPT | [Study in the States](https://studyinthestates.dhs.gov/sevis-help-hub/student-records/fm-student-employment/unemployment-counter): 90, or 150 in total with the STEM extension | Official |
| 3 years of OPT with a STEM degree | [Study in the States](https://studyinthestates.dhs.gov/stem-opt-hub/additional-resources/stem-opt-extension-overview): also needs an E-Verify employer and a training plan | Official |
| 1% tax on money sent abroad | [IRS](https://www.irs.gov/newsroom/treasury-irs-issue-proposed-regulations-on-the-new-remittance-transfer-tax-established-under-the-one-big-beautiful-bill) | Official |
| How the lottery level is set | [USCIS](https://www.uscis.gov/working-in-the-united-states/temporary-workers/h-1b-specialty-occupations/h-1b-electronic-registration-frequently-asked-questions): the pay, the type of job and the area. On the site you pick it yourself | Official |
| H-1B lottery chances | [90 FR 60864](https://www.govinfo.gov/content/pkg/FR-2025-12-29/html/2025-23853.htm). What the government expected, not what happened | Official forecast |
| How much currencies move in a year | 5% to 9%, in `data/seed.sql` | My guess |
| How much raises vary | About 2 points either way, in `futures.py` | My guess |
