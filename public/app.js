const { countries, cities } = JSON.parse(document.querySelector("#places").textContent);
const $ = (selector, inside = document) => inside.querySelector(selector);
const $$ = (selector, inside = document) => [...inside.querySelectorAll(selector)];
const form = $("#form");
const field = form.elements;

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const COSTS = { rent: "Rent", food: "Food", transport: "Transport", health: "Health insurance", other: "Phone, fun, the rest", sent_home: "Sent home" };
const THINGS = { family: "Family and friends", career: "Career growth", lifestyle: "Daily life" };
const COLORS = ["#e39700", "#8c1737", "#1b8a88"];
// What the page shows before anyone types
const START_LOAN = { country: "IN", borrowed: 5000000, rate_pct: 10 };
const START_JOBS = [{ country: "US", city: "chicago" }, { country: "IN", city: "bengaluru" }];
const THIRD_JOB = { country: "GB", city: "london" };

// Small helpers

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function option(value, text) {
  const node = element("option", "", text);
  node.value = value;
  return node;
}

// A word that explains itself when you hover, tap or tab to it
function term(text, tip) {
  const node = element("span", "term");
  const words = text.split(" ");
  const last = words.pop(); // the little "i" sticks to the last word
  node.append(words.join(" "), " ", element("span", "last", last));
  node.dataset.tip = tip;
  node.tabIndex = 0;
  node.setAttribute("role", "button");
  return node;
}

// Numbers we filled in stay grey until you type your own.
const isExample = (input) => input.classList.contains("example");
const markExample = (...inputs) => inputs.forEach((input) => input.classList.add("example"));

function money(amount, symbol) {
  const rounded = Math.round(amount);
  // India groups digits as 20,00,000
  const digits = Math.abs(rounded).toLocaleString(symbol === "₹" ? "en-IN" : "en-US");
  return (rounded < 0 ? "-" : "") + symbol + digits;
}

function shortMoney(amount, symbol) {
  const size = Math.abs(amount);
  const sign = amount < 0 ? "-" : "";
  const trim = (n) => String(Number(n.toFixed(n < 100 ? 1 : 0)));
  if (symbol === "₹") {
    if (size >= 1e7) return `${sign}₹${trim(size / 1e7)} crore`;
    if (size >= 1e5) return `${sign}₹${trim(size / 1e5)} lakh`;
  }
  if (size >= 1e6) return `${sign}${symbol}${trim(size / 1e6)}M`;
  if (size >= 1e3) return `${sign}${symbol}${trim(size / 1e3)}k`;
  return money(amount, symbol);
}

// 0% and 100% would sound certain, and nothing here is.
const percent = (share) => (share < 0.01 ? "<1%" : share > 0.99 ? ">99%" : `${Math.round(share * 100)}%`);

const monthYear = ([year, month]) => `${MONTHS[month - 1]} ${year}`;

function howLong(months) {
  const years = Math.floor(months / 12);
  const rest = months % 12;
  const parts = [];
  if (years) parts.push(`${years} year${years > 1 ? "s" : ""}`);
  if (rest) parts.push(`${rest} month${rest > 1 ? "s" : ""}`);
  return parts.join(" ") || "0 months";
}

// An empty box becomes null, so the server can say which one is missing.
const readNumber = (input) => (input.value === "" ? null : Number(input.value));

// Building the form

const oneOfEachCurrency = countries.filter((c, i) => countries.findIndex((d) => d.currency === c.currency) === i);

function addLoan(start = {}) {
  const box = $("#loan-template").content.firstElementChild.cloneNode(true);
  $("[data-loan=country]", box).replaceChildren(...oneOfEachCurrency.map((c) => option(c.code, c.currency)));
  for (const [name, value] of Object.entries({ country: "US", borrowed: 10000, rate_pct: 6, ...start })) {
    $(`[data-loan=${name}]`, box).value = value;
  }
  const amount = $("[data-loan=borrowed]", box);
  amount.dataset.usd = amount.value / countries.find((c) => c.code === $("[data-loan=country]", box).value).per_usd;
  markExample(amount, $("[data-loan=rate_pct]", box), $("[name=finish_year]", box));
  $("#loans").append(box);
  labelLoans();
}

function labelLoans() {
  const boxes = $$(".loan");
  boxes.forEach((box, i) => {
    $("legend", box).textContent = boxes.length > 1 ? `Loan ${i + 1}` : "My loan";
    $(".remove", box).hidden = i === 0; // the first box also holds the finish date
    if (i > 0) $(".finish", box)?.remove(); // you only finish college once
  });
  $("#add-loan").hidden = boxes.length >= 3;
}

let nextGroup = 0;

function addJob(start) {
  const box = $("#ticket-template").content.firstElementChild.cloneNode(true);
  $("[data-job=country]", box).replaceChildren(
    ...countries.map((c) => option(c.code, c.name)), option("other", "Another country"));
  $("[data-job=country]", box).value = start.country;
  const group = `live-${nextGroup++}`; // radio buttons need a name that no other ticket uses
  for (const radio of $$("[data-live]", box)) radio.name = group;
  $("#tickets").append(box);
  $("[data-live]", box).checked = true;
  countryChanged(box, start.city);
  labelJobs();
}

function labelJobs() {
  const boxes = $$(".ticket");
  boxes.forEach((box, i) => {
    box.className = `ticket job-${i}`;
    $(".job-letter", box).textContent = `Job ${"ABC"[i]}`;
    $(".remove", box).hidden = boxes.length === 1;
    $(".remove", box).setAttribute("aria-label", `Remove job ${"ABC"[i]}`);
  });
  $("#add-job").hidden = boxes.length >= 3;
  $("#add-job").textContent = boxes.length === 1 ? "+ Add another job" : "+ Add a third job";
  buildMatters(boxes.length);
  labelLeave();
}

// Ratings, lottery levels and the "leave" lists go by position. When a job goes away, the ones after
// it move up, so their answers have to move with them.
function forgetJob(gone) {
  const last = $$(".ticket").length - 1;
  for (let i = gone; i <= last; i++) {
    const answerAfter = (name, otherwise) => (i < last ? field[name(i + 1)].value : otherwise);
    for (const thing of Object.keys(THINGS)) {
      const name = (n) => `rating_${n}_${thing}`;
      field[name(i)].value = answerAfter(name, 3);
    }
    const level = (n) => `level_${n}`;
    field[level(i)].value = answerAfter(level, 1);
  }
  for (const select of [field.leave_from, field.leave_to]) {
    const now = Number(select.value);
    if (now === gone) select.value = ""; // labelLeave picks a new one
    else if (now > gone) select.value = now - 1;
  }
}

const jobInput = (box, name) => $(`[data-job=${name}]`, box);

function countryChanged(box, cityId) {
  const code = jobInput(box, "country").value;
  const country = countries.find((c) => c.code === code);
  const isOther = !country;
  for (const node of $$(".other", box)) node.hidden = !isOther;
  $(".city", box).hidden = isOther;
  jobInput(box, "city").replaceChildren(...cities.filter((c) => c.country === code)
    .map((c) => option(c.id, c.state && !c.name.includes(c.state) ? `${c.name}, ${c.state}` : c.name)));
  if (cityId) jobInput(box, "city").value = cityId;
  // Start from numbers in the new currency, so the boxes never hold another country's money.
  jobInput(box, "salary").value = country ? country.typical : 4000000;
  markExample(jobInput(box, "salary"));
  for (const name of ["signing_bonus", "yearly_bonus", "moving"]) jobInput(box, name).value = 0;
  $("[data-cost=sent_home]", box).value = 0;
  cityChanged(box);
}

const cityOf = (box) => cities.find((c) => c.id === jobInput(box, "city").value);

// Fills in the rent for living alone, with a roommate (60% of it) or with family (nothing).
function setRent(box) {
  const usual = cityOf(box)?.rent;
  const share = Number($("[data-live]:checked", box)?.dataset.live ?? 1);
  $("[data-cost=rent]", box).value = share === 0 ? 0 : usual ? Math.round(usual * share) : "";
}

function cityChanged(box) {
  const city = cityOf(box);
  for (const name of Object.keys(COSTS)) {
    if (name !== "sent_home") $(`[data-cost=${name}]`, box).value = city?.[name] ?? "";
  }
  if (!$("[data-live]:checked", box)) $("[data-live]", box).checked = true;
  setRent(box);
  $(".cost-source", box).textContent = !city ? "Put in what a month there would cost you."
    : city.rent === null ? "We don't have rent for this one, so put in yours. The rest is a rough guess."
    : city.country === "US" ? "Rent is from HUD for 2027. The rest is an estimate."
    : "These are rough numbers from December 2026. Change them if you know better.";
  // A city we have no rent for: open the box that needs filling in.
  if (!city || city.rent === null) $("[data-cost=rent]", box).closest("details").open = true;
}

function symbolOf(box) {
  const country = countries.find((c) => c.code === jobInput(box, "country").value);
  return country ? country.symbol : `${jobInput(box, "currency").value.toUpperCase()} `;
}

function placeName(box) {
  const country = jobInput(box, "country").value;
  if (country === "other") return jobInput(box, "name").value.trim() || "Another country";
  return cities.find((c) => c.id === jobInput(box, "city").value).name.replace("Another city in ", "").replace("the ", "");
}

// Two jobs in the same city need the letters to tell them apart.
function jobNames() {
  const names = $$(".ticket").map(placeName);
  return names.map((name, i) => (names.indexOf(name) !== names.lastIndexOf(name) ? `${name} (${"ABC"[i]})` : name));
}

function buildMatters(count) {
  const kept = Object.fromEntries($$("#matters input").map((input) => [input.name, input.value]));
  const grid = $("#matters");
  grid.style.setProperty("--columns", count + 1);
  const slider = (name, min, label) => {
    const wrap = element("span", "slide");
    const input = element("input");
    Object.assign(input, { type: "range", min, max: 5, step: 1, name, value: kept[name] ?? 3 });
    input.value = kept[name] ?? 3;
    input.setAttribute("aria-label", label);
    wrap.append(input, element("output"));
    return wrap;
  };
  const letters = [..."ABC"].slice(0, count);
  grid.replaceChildren(element("span", "corner"), element("b", "corner", "Matters to you"),
    ...letters.map((_, i) => element("b", "corner dot name")));
  for (const [key, text] of [["money", "Money"], ...Object.entries(THINGS)]) {
    grid.append(element("span", "thing", text), slider(`weight_${key}`, 0, `How much ${text.toLowerCase()} matters`));
    letters.forEach((letter, i) => grid.append(key === "money"
      ? element("span", "auto")
      : slider(`rating_${i}_${key}`, 1, `${text} rating for job ${letter}`)));
  }
}

function labelLeave() {
  const count = $$(".ticket").length;
  const names = jobNames();
  const abroad = names.findIndex((_, i) => i > 0 && !inUS(i));
  for (const [name, fallback] of [["leave_from", 0], ["leave_to", abroad > 0 ? abroad : 1]]) {
    const before = Number(field[name].value || Math.min(fallback, count - 1));
    field[name].replaceChildren(...names.map((text, i) => option(i, text)));
    field[name].value = before < count ? before : Math.min(fallback, count - 1);
  }
  if (count > 1 && field.leave_from.value === field.leave_to.value) {
    field.leave_to.value = field.leave_from.value === "0" ? 1 : 0;
  }
  $(".leave").hidden = count < 2;
}

// Things that depend on other answers

function refresh() {
  const boxes = $$(".ticket");
  for (const box of boxes) {
    const symbol = symbolOf(box);
    for (const node of $$(".money i", box)) node.textContent = symbol.trim();
    const total = $$("[data-cost]", box).reduce((sum, input) => sum + (Number(input.value) || 0), 0);
    $(".cost-total", box).textContent = money(total, symbol);
    const noOffer = jobInput(box, "no_offer").checked;
    $(".salary", box).hidden = noOffer;
    const city = cityOf(box);
    const named = jobInput(box, "country").value !== "other" || jobInput(box, "name").value.trim();
    $(".airport", box).textContent = city ? city.airport : !named ? "???" : placeName(box).replace(/[^\p{L}]/gu, "").slice(0, 3).toUpperCase();
  }
  for (const box of $$(".loan")) {
    $("[data-loan=study_years]", box).closest("label").hidden = $("[data-loan=builds]", box).value === "no";
  }
  // It's still our example until the loan and every salary are yours.
  $("#example-tag").hidden = ![...$$("[data-loan=borrowed]"), ...$$(".salary:not([hidden]) input")].some(isExample);
  const names = jobNames();
  for (const select of [field.leave_from, field.leave_to]) [...select.options].forEach((o, i) => { o.textContent = names[i]; });
  $(".leave-parts").hidden = !field.leave.checked;
  const switching = boxes.length > 1 && isSwitch(Number(field.leave_from.value), Number(field.leave_to.value));
  $("#leave-label").textContent = switching ? "What if I switch jobs?" : "What if I have to leave?";
  // Show which box is empty, not only the message at the top
  for (const input of $$("input[type=number]")) {
    if (input.value === "" && !input.closest("[hidden]")) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
  }

  const us = boxes.some((box) => jobInput(box, "country").value === "US");
  for (const node of $$(".us-only")) node.hidden = !us;
  const onF1 = us && field.visa.value !== "resident";
  $$("#levels label").forEach((label, i) => {
    label.hidden = !onF1 || !boxes[i] || jobInput(boxes[i], "country").value !== "US";
    $("span", label).textContent = `For the lottery, ${names[i]} counts as`;
  });
  $("#levels-note").hidden = !onF1;
  for (const node of $$(".f1-only")) node.hidden = field.visa.value === "resident";
  $("#late-note").hidden = !(us && field.visa.value !== "resident" && Number(field.late_months.value) >= 3);
  const currency = $("[data-loan=country]").selectedOptions[0].textContent;
  $("#currency-label").textContent = `The ${currency}`;

  for (const output of $$("output")) {
    const input = output.parentElement.querySelector("input");
    const { unit = "" } = input.dataset;
    const sign = "sign" in input.dataset && input.value > 0 ? "+" : "";
    output.textContent = sign + input.value + (input.value === "1" ? unit.replace(/s$/, "") : unit);
  }
}

function readForm() {
  const boxes = $$(".ticket");
  const text = (box, name) => jobInput(box, name).value;
  const amount = (box, name) => readNumber(jobInput(box, name));
  return {
    jobs: boxes.map((box, i) => ({
      country: text(box, "country"), city: text(box, "city"), name: text(box, "name"), currency: text(box, "currency"),
      per_usd: amount(box, "per_usd"), payslip_before: amount(box, "payslip_before"), payslip_after: amount(box, "payslip_after"),
      wage_level: Number(field[`level_${i}`].value),
      no_offer: jobInput(box, "no_offer").checked, salary: amount(box, "salary"),
      yearly_bonus: amount(box, "yearly_bonus"), signing_bonus: amount(box, "signing_bonus"),
      raise_pct: amount(box, "raise_pct"), moving: amount(box, "moving"),
      costs: Object.fromEntries($$("[data-cost]", box).map((input) => [input.dataset.cost, readNumber(input)])),
      ratings: Object.fromEntries(Object.keys(THINGS).map((t) => [t, readNumber(field[`rating_${i}_${t}`])])),
    })),
    loans: $$(".loan").map((box) => {
      const get = (name) => $(`[data-loan=${name}]`, box);
      return {
        country: get("country").value, borrowed: readNumber(get("borrowed")), rate_pct: readNumber(get("rate_pct")),
        study_years: get("builds").value === "no" ? 0 : readNumber(get("study_years")),
        grace_months: readNumber(get("grace_months")), repay_years: readNumber(get("repay_years")),
      };
    }),
    finish: { year: readNumber(field.finish_year), month: Number(field.finish_month.value) },
    visa: field.visa.value,
    first_year: readNumber(field.first_year),
    stem: field.stem.value === "yes",
    show: showCountry(),
    extra_pct: Number(field.extra_pct.value),
    goal_years: Number(field.goal_years.value),
    what_if: Object.fromEntries(["late_months", "rate_up", "salary_pct", "currency_pct"].map((n) => [n, Number(field[n].value)])),
    leave: field.leave.checked && boxes.length > 1 && field.leave_from.value !== field.leave_to.value
      ? { from: Number(field.leave_from.value), years: Number(field.leave_years.value), to: Number(field.leave_to.value) } : null,
    weights: Object.fromEntries(["money", ...Object.keys(THINGS)].map((t) => [t, readNumber(field[`weight_${t}`])])),
  };
}

// Showing the results

let picked = null; // the currency they chose for the results, if they chose one

// Until then: dollars, or the local currency when every job is in the same country.
function showCountry() {
  if (picked) return picked;
  const first = countries.find((c) => c.code === $("[data-job=country]").value);
  const allSame = $$("[data-job=country]").every((select) => select.value === first?.code);
  return allSame ? oneOfEachCurrency.find((c) => c.currency === first.currency).code : "US";
}

function currencyPicker() {
  const select = element("select");
  select.setAttribute("aria-label", "Currency for the results");
  select.replaceChildren(...oneOfEachCurrency.map((c) => option(c.code, c.currency)));
  select.value = showCountry();
  select.addEventListener("input", (event) => {
    event.stopPropagation();
    picked = select.value;
    update();
  });
  return select;
}

// Which job is clearly ahead. -1 if there's only one, or it's a tie.
function winnerOf({ jobs, has_debt }) {
  const points = jobs.map((job) => (has_debt ? -(job.debt_free ?? Infinity) : job.worth[5]));
  const best = Math.max(...points);
  const isClear = jobs.length > 1 && best > -Infinity && points.filter((p) => p === best).length === 1;
  return isClear ? points.indexOf(best) : -1;
}

// How long the loan lasts after a student work permit ends
function monthsPastPermit({ has_debt }, job) {
  if (!has_debt || !job.visa_until) return 0;
  if (!job.date) return Infinity;
  return (job.date[0] - job.visa_until[0]) * 12 + job.date[1] - job.visa_until[1];
}

function showTickets(result) {
  const { jobs, has_debt, show, goal_years } = result;
  $$(".ticket").forEach((box, i) => {
    const job = jobs[i];
    const date = $(".date", box);
    const text = !has_debt ? money(job.worth[5], show.symbol) : job.date ? monthYear(job.date) : "Not this way";
    if (date.textContent && date.textContent !== text) {
      date.classList.remove("printed");
      void date.offsetWidth; // makes the browser start the animation again
      date.classList.add("printed");
    }
    date.textContent = text;
    $(".stub-label", box).textContent = has_debt ? "Debt-free" : "Saved after 5 years";
    $(".after", box).textContent = !has_debt ? "" : job.date
      ? `${howLong(job.debt_free)} after college`
      : job.month.left <= 0 ? "The bills are bigger than the pay." : "The loan would take over 30 years.";

    const change = $(".change", box);
    const moved = has_debt && job.debt_free && job.debt_free_before ? job.debt_free - job.debt_free_before : 0;
    change.textContent = moved ? `${howLong(Math.abs(moved))} ${moved > 0 ? "later" : "sooner"} than your plan` : "";
    change.classList.toggle("better", moved < 0);

    $(".stamp", box).hidden = i !== winnerOf(result);
    $(".stamp", box).textContent = has_debt ? "Gets there first" : "Saves the most";

    const warnings = [];
    if (monthsPastPermit(result, job) > 0) warnings.push("Your student work permit ends before that, so you'd need another visa.");
    if (job.short >= 1) warnings.push(`You'd run short by up to ${money(job.short, show.symbol)} before things get better. You'd need cheaper rent or more pay.`);
    $(".warn", box).replaceChildren(...warnings.map((text) => element("span", "", text)));
    $(".warn", box).hidden = !warnings.length;

    const facts = [["Left every month", money(job.month.left, show.symbol), "Your pay after tax, rent, food and the rest."]];
    const more = [];
    if (has_debt) {
      if (job.payment) more.push(["Loan payment", money(job.payment, show.symbol), "What the bank wants every month."]);
      if (job.date) more.push(["Interest in total", money(job.interest, show.symbol), "What the loan costs you on top of what you borrowed."]);
      more.push([`Salary to be free in ${goal_years} year${goal_years > 1 ? "s" : ""}`,
                  job.needed ? money(job.needed, job.symbol) : "None is enough", "The lowest salary that pays off the loan by then."]);
    }
    const chance = result.futures?.jobs[i].by_year[goal_years - 1];
    if (chance !== undefined) facts.push([`Free within ${goal_years} year${goal_years > 1 ? "s" : ""}`, percent(chance), `How often it worked out in 1,000 tries. ${leftOut(result, i, true)}`]);
    if (job.visa_until) more.push(["Work permit ends about", monthYear(job.visa_until), "This is OPT, the time a student visa gives you to work after college."]);
    for (const [list, rows] of [[".main-facts", facts], [".more-facts", more]]) {
      $(list, box).replaceChildren(...rows.flatMap(([name, value, tip]) => {
        const title = element("dt");
        title.append(term(name, tip));
        return [title, element("dd", "", value)];
      }));
    }
    $(".more-facts", box).closest("details").hidden = !more.length;
    showBarcode($(".barcode", box), job.month);
  });
}

// The bars are your month: every bar is a tax, a cost or what's left, as wide as its share.
function showBarcode(box, month) {
  const parts = [...month.taxes.map(([, amount]) => amount), ...Object.values(month.costs), Math.max(month.left, 0)];
  const total = parts.reduce((a, b) => a + b, 0) || 1;
  box.replaceChildren(...parts.filter((p) => p / total > 0.004).flatMap((part) => {
    const bar = element("i");
    bar.style.width = `${(part / total) * 60}%`;
    const thin = element("i");
    thin.style.width = "3px";
    return [bar, thin];
  }));
}

function showHeadline(result, names) {
  const { jobs, has_debt, show, owed, borrowed, start, goal_years } = result;
  const order = jobs.map((job, i) => ({ ...job, name: names[i] }));
  const headline = $("#headline");
  const summary = $("#summary");
  if (has_debt) {
    order.sort((a, b) => (a.debt_free ?? Infinity) - (b.debt_free ?? Infinity));
    const [first, second] = order;
    const noOffers = $$("[data-job=no_offer]").every((box) => box.checked);
    if (noOffers && jobs.every((job) => job.needed)) {
      const salaries = jobs.map((job, i) => `${money(job.needed, job.symbol)} in ${names[i]}`);
      headline.textContent = `To be debt-free in ${goal_years} year${goal_years > 1 ? "s" : ""}, you'd need ${salaries.join(" or ")}.`;
    } else if (!first.debt_free) headline.textContent = "None of these pays off your loan. Try a higher salary or lower rent.";
    else if (!second) headline.textContent = `${first.name} gets you debt-free in ${monthYear(first.date)}.`;
    else if (!second.debt_free) headline.textContent = `Only ${first.name} gets you debt-free.`;
    else if (first.debt_free === second.debt_free) headline.textContent = `${first.name} and ${second.name} get you debt-free at the same time.`;
    else {
      const gap = second.debt_free - first.debt_free;
      const time = gap < 24 ? howLong(gap) : `about ${Math.round(gap / 12)} years`;
      headline.textContent = `${first.name} gets you debt-free ${time} before ${second.name}.`;
    }
    const grew = Math.round(owed - borrowed);
    summary.textContent = grew > 0
      ? `You borrow ${money(borrowed, show.symbol)}, but interest builds up while you study. You'll owe ${money(owed, show.symbol)} when you finish in ${monthYear(start)}.`
      : `You'll owe ${money(owed, show.symbol)} when you finish in ${monthYear(start)}.`;
  } else {
    order.sort((a, b) => b.worth[5] - a.worth[5]);
    const [first, second] = order;
    headline.textContent = second
      ? `${first.name} leaves you ${money(first.worth[5] - second.worth[5], show.symbol)} more than ${second.name} after 5 years.`
      : `You'd have ${money(first.worth[5], show.symbol)} after 5 years in ${first.name}.`;
    summary.textContent = "";
  }
  // Keep "debt-free" on one line.
  const [before, after] = headline.textContent.split("debt-free");
  if (after !== undefined) headline.replaceChildren(before, element("span", "together", "debt-free"), after);
  summary.append(" Show money in ", currencyPicker());
}

// What the 1,000 tries leave out. It goes next to every percentage, so nobody reads it as the whole story.
// With no job outside the US there's nowhere to go if you lose the lottery, so those tries assume you stay.
function leftOut({ jobs, futures }, i, short) {
  if (!jobs[i].visa_until) return "Not counting layoffs.";
  if (!futures.jobs[i].visa) return short ? "Assumes you get to stay in the US." : "This assumes you get to stay in the US. Add a job in another country to see what happens if you can't.";
  return "Not counting layoffs or refused visas.";
}

// Going from one US job to another isn't leaving, it's switching.
const inUS = (i) => jobInput($$(".ticket")[i], "country").value === "US";
const isSwitch = (from, to) => inUS(from) && inUS(to);

// The four things to know about the job that wins
function showFacts(result, names) {
  const { jobs, show, has_debt, futures, leave, goal_years } = result;
  const best = Math.max(winnerOf(result), 0);
  const job = jobs[best];
  const facts = [
    has_debt ? ["Debt-free", job.date ? monthYear(job.date) : "Not this way", `${names[best]}, if it goes to plan`]
      : ["Saved after 5 years", money(job.worth[5], show.symbol), names[best]],
    ["Left every month", money(job.month.left, show.symbol), has_debt ? "After tax and bills, before the loan" : "After tax and bills"],
  ];
  if (futures) {
    facts.push(["When things change", percent(futures.jobs[best].by_year[goal_years - 1]),
      `of 1,000 tries got there in ${goal_years} year${goal_years > 1 ? "s" : ""}. ${leftOut(result, best, true)}`]);
  }
  if (leave && leave.from === best) {
    facts.push([isSwitch(leave.from, leave.to) ? "If you switch jobs" : "If you have to leave",
      !has_debt ? money(leave.worth[5], show.symbol) : leave.date ? monthYear(leave.date) : "Not this way", `after ${leave.years} year${leave.years > 1 ? "s" : ""}, then work in ${names[leave.to]}`]);
  }
  $("#facts").replaceChildren(...facts.map(([title, value, note]) => {
    const box = element("div");
    box.append(element("dt", "", title), element("dd", "big", value), element("dd", "", note));
    return box;
  }));
}

// Says in words why the best job won, against the one right behind it.
function showWhy(result, names) {
  const { jobs, show, has_debt } = result;
  const best = winnerOf(result);
  $("#why").hidden = best < 0;
  if (best < 0) return;
  const rank = (job) => (has_debt ? job.debt_free ?? Infinity : -job.worth[5]);
  const next = jobs.map((_, i) => i).filter((i) => i !== best).sort((a, b) => rank(jobs[a]) - rank(jobs[b]))[0];
  const [a, b] = [jobs[best].month, jobs[next].month];
  const living = ({ costs }) => Object.values(costs).reduce((sum, cost) => sum + cost, 0) - costs.sent_home;
  const cash = (amount) => money(Math.abs(amount), show.symbol);
  const more = (amount) => `${cash(amount)} ${amount >= 0 ? "more" : "less"}`;

  const left = a.left - b.left;
  const pay = a.gross - b.gross;
  const tax = (a.gross - a.take_home) - (b.gross - b.take_home);
  const lines = [
    `In your first year, ${names[best]} leaves you ${more(left)} a month than ${names[next]}, after tax and bills.`,
    `The pay is ${Math.abs(pay) < 1 ? "the same" : `${more(pay)} a month`}. You also pay ${more(tax)} in tax and ${more(living(a) - living(b))} to live there.`,
  ];
  if (a.costs.sent_home || b.costs.sent_home) {
    const sent = [[a, best], [b, next]].filter(([month]) => month.costs.sent_home)
      .map(([month, i]) => `${cash(month.costs.sent_home)} a month from ${names[i]}`);
    lines.push(`You'd also send home ${sent.join(" and ")}.`);
  }
  if (left <= 0) lines.push("It still wins because of the rest: bonuses, raises, moving costs, and how taxes change later.");
  if (has_debt) {
    const { match, symbol, salary } = jobs[next];
    const hasOffer = !jobInput($$(".ticket")[next], "no_offer").checked;
    lines.push(match
      ? `${names[next]} would have to pay ${money(match, symbol)} a year to be just as fast.${hasOffer ? ` You put in ${money(salary, symbol)}.` : ""}`
      : `No salary we can try in ${names[next]} would be just as fast.`);
  }
  const past = monthsPastPermit(result, jobs[best]);
  if (past > 0 && past < Infinity) {
    lines.push(`Watch out: your student work permit would end ${howLong(past)} before the loan is gone. You'd need another visa to stay.`);
  }
  $("#why h3").textContent = `Why ${names[best]} wins`;
  $("#why ul").replaceChildren(...lines.map((line) => element("li", "", line)));
}

// The bar at the bottom of a phone
function showPeek(result, names) {
  const best = winnerOf(result);
  const job = result.jobs[best];
  $("#peek").replaceChildren(
    element("span", "", !job ? "Your answer is ready" : result.has_debt
      ? `${names[best]} is fastest: ${monthYear(job.date)}` : `${names[best]} saves the most`),
    element("span", "", "See why"));
}

const SVG = "http://www.w3.org/2000/svg";
function svg(tag, attributes, text) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

// Round step sizes (1, 2 or 5 times a power of ten) so the grid lines are easy to read
function niceStep(range) {
  const rough = range / 4;
  const size = 10 ** Math.floor(Math.log10(rough));
  return size * [1, 2, 5, 10].find((n) => n * size >= rough);
}

let chartYear = 5; // the year they're looking at on the chart

// Slide across the chart, or use the arrow keys, and it tells you where each job leaves you that year.
function followYear(chart, lines, { x, y, top, bottom, width, start, show, has_debt }) {
  const guide = svg("line", { y1: top, y2: bottom, class: "guide" });
  const dots = lines.map((line) => svg("circle", { r: 5, class: `now ${line.key}` }));
  chart.append(guide, ...dots);
  const goTo = (year) => {
    chartYear = Math.min(Math.max(year, 0), 10);
    guide.setAttribute("x1", x(chartYear));
    guide.setAttribute("x2", x(chartYear));
    const words = lines.map((line, i) => {
      const worth = line.worth[chartYear];
      dots[i].setAttribute("cx", x(chartYear));
      dots[i].setAttribute("cy", y(worth));
      const size = shortMoney(Math.abs(worth), show.symbol);
      return has_debt ? `${size} ${worth < 0 ? "in debt" : "saved"}` : `${worth < 0 ? "-" : ""}${size}`;
    });
    $("#chart-now").replaceChildren(element("b", "", start + chartYear), ...lines.map((line, i) => {
      const item = element("span", line.key === "leaving" ? "" : "dot", line.key === "leaving" ? `${line.label}: ` : `${line.name}: `);
      if (line.key !== "leaving") item.style.setProperty("--key", COLORS[line.key.at(-1)]);
      item.append(element("strong", "", words[i]));
      return item;
    }));
    chart.setAttribute("aria-valuenow", chartYear);
    chart.setAttribute("aria-valuetext", `${start + chartYear}. ${lines.map((line, i) => `${line.name}: ${words[i]}`).join(". ")}`);
  };
  const follow = (event) => {
    const box = chart.getBoundingClientRect();
    const at = ((event.clientX - box.left) / box.width) * width;
    goTo(Math.round(((at - x(0)) / (x(10) - x(0))) * 10));
  };
  chart.addEventListener("pointermove", follow);
  chart.addEventListener("pointerdown", follow);
  chart.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[event.key];
    if (!step) return;
    event.preventDefault();
    goTo(chartYear + step);
  });
  goTo(chartYear);
}

function showChart(result, names) {
  const { jobs, leave, show, has_debt } = result;
  const box = $("#chart");
  const width = Math.max(box.clientWidth, 280);
  const small = width < 640;
  const height = small ? 300 : 380;
  const edge = { left: small ? 74 : 84, right: small ? 12 : 170, top: 20, bottom: 34 };
  $("#chart-title").textContent = has_debt ? "When each job gets you out of debt" : "How much each job lets you save";

  const lines = [
    ...(leave ? [{ key: "leaving", label: isSwitch(leave.from, leave.to) ? "If you switch" : "If you leave", name: `${names[leave.from]}, then ${names[leave.to]}`, ...leave }] : []),
    ...jobs.map((job, i) => ({ key: `job-${i}`, name: names[i], ...job })),
  ];
  const all = [0, ...lines.flatMap((l) => l.worth)];
  const step = niceStep(Math.max(...all) - Math.min(...all) || 1);
  const low = Math.floor(Math.min(...all) / step) * step;
  const high = Math.max(Math.ceil(Math.max(...all) / step) * step, low + step);
  const x = (year) => edge.left + (year / 10) * (width - edge.left - edge.right);
  const y = (amount) => edge.top + ((high - amount) / (high - low)) * (height - edge.top - edge.bottom);

  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, tabindex: 0, role: "slider", "aria-label": "Pick a year to see where each job leaves you",
    "aria-valuemin": 0, "aria-valuemax": 10 });
  // Above the line you have savings, below it you're in debt. Say so on the chart itself.
  if (low < 0) {
    chart.append(svg("rect", { x: edge.left, y: y(0), width: x(10) - edge.left, height: y(low) - y(0), class: "debt-zone" }));
    // Put it on the side where the lines are further away.
    const lowest = (from, to) => Math.min(...lines.flatMap((line) => line.worth.slice(from, to)));
    const spot = lowest(0, 3) > lowest(8, 11) ? { x: edge.left + 10 } : { x: x(10) - 8, "text-anchor": "end" };
    if (y(low) - y(0) > 24) chart.append(svg("text", { ...spot, y: y(low) - 9, class: "zone" }, "In debt"));
    chart.append(svg("text", { x: edge.left + 10, y: edge.top + 18, class: "zone" }, "Savings"));
  }
  for (let amount = low; amount <= high + step / 2; amount += step) {
    const isZero = Math.abs(amount) < step / 2;
    chart.append(svg("line", { x1: edge.left, x2: x(10), y1: y(amount), y2: y(amount), class: isZero ? "zero" : "grid" }));
    chart.append(svg("text", { x: edge.left - 8, y: y(amount) + 5, "text-anchor": "end" }, shortMoney(isZero ? 0 : amount, show.symbol)));
  }
  for (let year = 0; year <= 10; year += small ? 5 : 2) {
    chart.append(svg("text", { x: x(year), y: height - 6, "text-anchor": year === 10 && small ? "end" : "middle" }, result.start[0] + year));
  }
  for (const line of lines) {
    chart.append(svg("polyline", { points: line.worth.map((v, i) => `${x(i)},${y(v)}`).join(" "), class: `path ${line.key}` }));
  }
  const dates = [];
  for (const line of lines) {
    const years = line.debt_free / 12;
    if (!has_debt || !line.debt_free || years > 10) continue;
    const before = Math.min(Math.floor(years), 9);
    const value = line.worth[before] + (line.worth[before + 1] - line.worth[before]) * (years - before);
    // The date goes next to its circle, unless it would sit on top of another one.
    const spot = { x: x(years), y: y(value) - 16 };
    if (line.date && line.key !== "leaving" && !dates.some((d) => Math.abs(d.x - spot.x) < 80 && Math.abs(d.y - spot.y) < 20)) {
      dates.push(spot);
      chart.append(svg("text", { ...spot, "text-anchor": "end", class: "when" }, monthYear(line.date)));
    }
    chart.append(svg("circle", { cx: x(years), cy: y(value), r: 7, class: line.key === "leaving" ? "" : line.key, ...(line.key === "leaving" && { stroke: "currentColor" }) }));
  }
  followYear(chart, lines, { x, y, top: edge.top, bottom: height - edge.bottom, width, start: result.start[0], show, has_debt });
  const parts = [chart];
  if (small) {
    const legend = element("ul", "legend");
    lines.forEach((line) => {
      const item = element("li", line.key === "leaving" ? "leaving" : "", line.name);
      if (line.key !== "leaving") item.style.setProperty("--key", COLORS[line.key.at(-1)]);
      legend.append(item);
    });
    parts.push(legend);
  } else {
    // Names go at the end of each line. Push them apart if they would overlap.
    const ends = lines.map((line) => ({ name: line.key === "leaving" ? line.label : line.name, at: y(line.worth[10]) })).sort((p, q) => p.at - q.at);
    ends.forEach((end, i) => { if (i) end.at = Math.max(end.at, ends[i - 1].at + 20); });
    const over = ends.at(-1).at - (height - edge.bottom);
    if (over > 0) ends.forEach((end) => { end.at -= over; });
    for (const { name, at } of ends) {
      chart.append(svg("text", { x: x(10) + 12, y: at + 5, class: "end" }, name.length > 19 ? `${name.slice(0, 18)}…` : name));
    }
  }
  box.replaceChildren(...parts);

  $("#leave-result").textContent = !leave ? "" : has_debt
    ? (leave.date ? `Then you'd be debt-free in ${monthYear(leave.date)}.` : "Then this job alone wouldn't pay off the loan.")
    : `Then you'd have ${money(leave.worth[5], show.symbol)} after 5 years.`;
}

// One dot per future. Filled means debt-free in time.
function drawDots(canvas, share, count) {
  const columns = 50;
  const rows = count / columns;
  const size = canvas.clientWidth / columns;
  const scale = devicePixelRatio || 1;
  canvas.width = canvas.clientWidth * scale;
  canvas.height = size * rows * scale;
  const pen = canvas.getContext("2d");
  pen.scale(scale, scale);
  for (let i = 0; i < count; i++) {
    pen.beginPath();
    pen.arc((i % columns + 0.5) * size, (Math.floor(i / columns) + 0.5) * size, size * 0.36, 0, 7);
    pen.fillStyle = i < Math.round(share * count) ? "#f5a614" : "rgb(255 255 255 / .2)";
    pen.fill();
  }
}

// The dots light up one by one the first time you scroll to them.
let dotsSeen = matchMedia("(prefers-reduced-motion: reduce)").matches;

function drawChances(lit) {
  const { futures, goal_years } = lastResult;
  $$("#chances canvas").forEach((canvas, i) => drawDots(canvas, futures.jobs[i].by_year[goal_years - 1] * lit, futures.count));
}

new IntersectionObserver(([entry]) => {
  if (dotsSeen || !entry.isIntersecting || !lastResult?.futures) return;
  dotsSeen = true;
  const began = performance.now();
  requestAnimationFrame(function light(now) {
    const lit = Math.min(Math.max((now - began) / 1400, 0), 1);
    if (lastResult.futures) drawChances(lit);
    if (lit < 1) requestAnimationFrame(light);
  });
}, { rootMargin: "0px 0px -25% 0px" }).observe($("#chances"));

function showFutures(result, names) {
  const { futures, start, goal_years } = result;
  $("#futures").hidden = !futures;
  if (!futures) return;
  const after = (months) => {
    const month = start[1] - 1 + months;
    return monthYear([start[0] + Math.floor(month / 12), (month % 12) + 1]);
  };
  const usually = (months) => (months ? `debt-free around ${after(months)}` : "not debt-free in 15 years");
  // Someone without a visa goes to the first job outside the US, or the one picked under the chart.
  const boxes = $$(".ticket");
  const abroad = (i) => jobInput(boxes[i], "country").value !== "US";
  const home = result.leave && abroad(result.leave.to) ? result.leave.to : boxes.findIndex((_, i) => abroad(i));

  $("#chances").replaceChildren(...futures.jobs.map((job, i) => {
    const share = job.by_year[goal_years - 1];
    const box = element("div", "chance");
    const big = element("p", "percent-big");
    big.append(element("b", "", percent(share)), element("span", "", `of the 1,000 tries got you debt-free in ${goal_years} year${goal_years > 1 ? "s" : ""}`));
    const dots = element("canvas");
    dots.setAttribute("role", "img");
    dots.setAttribute("aria-label", `${Math.round(share * futures.count)} of ${futures.count} dots are filled in`);
    box.append(element("h3", "", names[i]), big, dots, element("p", "left-out", leftOut(result, i)));

    // Good and bad are the 100th and 900th of the 1,000, so one very lucky future doesn't decide them.
    const cases = element("dl", "cases");
    for (const [name, months, meaning] of [
      ["Goes well", job.early, "fastest 10%"],
      ["In the middle", job.typical, "half by then"],
      ["Goes badly", job.late, "slowest 10%"],
    ]) {
      const one = element("div");
      one.append(element("dt", "", name), element("dd", "", months ? after(months) : "15+ years"), element("dd", "meaning", meaning));
      cases.append(one);
    }
    box.append(cases);
    if (job.visa) {
      const picked = Math.round(job.visa.picked * futures.count);
      if (picked) box.append(element("p", "", `Picked in the lottery (${picked}): ${usually(job.visa.if_picked)}`));
      box.append(element("p", "", `${picked ? "Not picked" : "No visa"}, move to ${names[home]} (${futures.count - picked}): ${usually(job.visa.if_not)}`));
    }
    return box;
  }));
  drawChances(dotsSeen ? 1 : 0);

  const notes = ["We only play it 1,000 times, so every chance here can be off by about 3 points, and by more if our guesses are off."];
  if (result.jobs.some((job) => job.visa_until)) {
    notes.unshift(home < 0
      ? "Add a job outside the US to see what happens if you aren't picked. Right now this assumes you always get to stay."
      : `You'd get ${futures.tries} ${futures.tries === 1 ? "try" : "tries"} before your student work permit ends. Being picked isn't a visa yet: your employer still has to apply and get approved. This assumes that goes fine.`);
  }
  $("#futures-note").textContent = notes.join(" ");
}

// The same dates as the tickets, close to the sliders
function showLive(result, names) {
  $("#live").replaceChildren(...result.jobs.map((job, i) => {
    const item = element("li");
    item.style.setProperty("--key", COLORS[i]);
    item.append(names[i], element("strong", "", $$(".ticket .date")[i].textContent), element("span", "", $$(".ticket .change")[i].textContent));
    return item;
  }));
}

function tableHead(titles, names) {
  const row = element("tr");
  titles.forEach((title, i) => {
    const cell = element("th", names && i ? "dot" : "", title);
    cell.scope = "col";
    if (names && i) cell.style.setProperty("--key", COLORS[i - 1]);
    row.append(cell);
  });
  const head = element("thead");
  head.append(row);
  return head;
}

function tableRow(name, cells, className, color) {
  const row = element("tr", className);
  const head = element("th", color ? "dot" : "", name);
  head.scope = "row";
  if (color) head.style.setProperty("--key", color);
  row.append(head, ...cells.map((text) => element("td", "", text)));
  return row;
}

function showYears(result, names) {
  const { jobs, leave, show, has_debt } = result;
  const format = innerWidth < 760 ? shortMoney : money;
  const years = [1, 3, 5, 10];
  const cells = (job) => years.map((year) => format(job.worth[year], show.symbol));
  const body = element("tbody");
  body.append(...jobs.map((job, i) => tableRow(names[i], cells(job), "", COLORS[i])));
  if (leave) body.append(tableRow(`${names[leave.from]} for ${leave.years}, then ${names[leave.to]}`, cells(leave), "", "var(--ink)"));
  $("#years").replaceChildren(
    tableHead([has_debt ? "Saved minus debt after" : "Saved after", ...years.map((y) => `${y} year${y > 1 ? "s" : ""}`)]), body);
}

function showBars(months, show, names) {
  const sum = (numbers) => numbers.reduce((total, n) => total + n, 0);
  const rows = months.map((m) => ({
    tax: m.gross - m.take_home, costs: sum(Object.values(m.costs)), left: Math.max(m.left, 0),
  }));
  const longest = Math.max(...rows.map((row) => sum(Object.values(row))));
  const legend = element("ul", "legend");
  for (const [text, color] of [["Tax", "#8c1737"], [months.some((m) => m.costs.sent_home) ? "Living costs and money sent home" : "Living costs", "var(--teal)"], ["Left for the loan and you", "var(--marigold)"]]) {
    const item = element("li", "", text);
    item.style.setProperty("--key", color);
    legend.append(item);
  }
  const width = $("#bars").clientWidth;
  $("#bars").replaceChildren(legend, ...rows.flatMap((row, i) => {
    const bar = element("div", "bar");
    for (const [part, amount] of Object.entries(row)) {
      if (amount <= 0) continue;
      const share = amount / longest;
      // Only write the amount if it fits. The table below has every number.
      const piece = element("span", `part ${part}`, share * width > 105 ? money(amount, show.symbol) : "");
      piece.style.width = `${share * 100}%`;
      bar.append(piece);
    }
    const name = element("b", "", names[i]);
    name.append(element("span", months[i].left < 0 ? "short" : "", `${money(Math.abs(months[i].left), show.symbol)} ${months[i].left < 0 ? "short" : "left"}`));
    return [name, bar];
  }));
}

function showMonths(result, names) {
  const { jobs, show } = result;
  const months = jobs.map((job) => job.month);
  showBars(months, show, names);
  const row = (name, pick, className) => tableRow(name, months.map((m) => (pick(m) === undefined ? "–" : money(pick(m), show.symbol))), className);
  // Places have different taxes, so line them up by name.
  const taxNames = [...new Set(months.flatMap((m) => m.taxes.map(([name]) => name)))];
  const taxOf = (month, name) => month.taxes.find(([n]) => n === name)?.[1];
  const body = element("tbody");
  body.append(
    row("Pay", (m) => m.gross, "strong"),
    row("Tax", (m) => m.take_home - m.gross),
    ...(taxNames.length > 1 ? taxNames.map((name) => row(name, (m) => (taxOf(m, name) === undefined ? undefined : -taxOf(m, name)), "minor")) : []),
    ...Object.entries(COSTS).filter(([key]) => key !== "sent_home" || months.some((m) => m.costs.sent_home))
      .map(([key, name]) => row(name, (m) => -m.costs[key])),
    row("Left for the loan and you", (m) => m.left, "strong"),
  );
  $("#months").replaceChildren(tableHead(["Each month", ...names], true), body);
}

function showScore(result, names) {
  $$("#matters .name").forEach((node, i) => {
    node.textContent = names[i];
    node.style.setProperty("--key", COLORS[i]);
  });
  // On a phone the grid turns into a list, so every slider carries its own label.
  $$("#matters .auto").forEach((node, i) => {
    const job = result.jobs[i];
    node.textContent = result.has_debt ? (job.date ? `Free ${monthYear(job.date)}` : "Not debt-free") : shortMoney(job.worth[5], result.show.symbol);
    node.dataset.label = names[i];
  });
  for (const input of $$("#matters input")) {
    input.parentElement.dataset.label = input.name.startsWith("weight") ? "Matters to you" : names[input.name.split("_")[1]];
  }
  const scores = result.jobs.map((job, i) => ({ name: names[i], points: Math.round(job.score) })).sort((a, b) => b.points - a.points);
  $("#score").textContent = result.jobs[0].score === null
    ? "Move at least one “matters to you” slider above 0."
    : `${scores.map((s) => `${s.name}: ${s.points}`).join(", ")} out of 100.`;
}

function show(result) {
  const names = jobNames();
  showTickets(result);
  showHeadline(result, names);
  showFacts(result, names);
  showWhy(result, names);
  showPeek(result, names);
  showChart(result, names);
  showFutures(result, names);
  showLive(result, names);
  showYears(result, names);
  showMonths(result, names);
  showScore(result, names);
  $("#tax-years").textContent = [...new Set(result.jobs.filter((job) => job.tax_year)
    .map((job) => `${job.country}: ${job.tax_year}`))].join(". ");
  const used = [...$$("[data-loan=country]"), ...$$("[data-job=country]")].map((select) => select.value);
  const rates = oneOfEachCurrency
    .filter((c) => c.code !== "US" && used.some((code) => countries.find((d) => d.code === code)?.currency === c.currency))
    .map((c) => `${c.symbol}${c.per_usd}`).join(" or ");
  $("#rates").textContent = rates && `$1 is ${rates}.`;
}

function showError(message) {
  $("#error").textContent = message;
  $("#error").hidden = false;
  $("main").classList.add("stale");
  $("#peek").replaceChildren(element("span", "", message));
}

// Talking to the server

const send = (url) => fetch(url, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(readForm()),
});

let latest = 0;
let lastResult = null;

async function update() {
  const turn = ++latest; // a slow old answer must not replace a newer one
  try {
    const response = await send("/api/compare");
    const result = await response.json();
    if (turn !== latest) return;
    if (!response.ok) return showError(result.error);
    lastResult = result;
    $("#error").hidden = true;
    $("main").classList.remove("stale");
    show(result);
  } catch (error) {
    console.error(error);
    if (turn === latest) showError("Couldn't reach the calculator. Check your internet, then change any number to try again.");
  }
}

let timer;
function updateSoon() {
  refresh();
  clearTimeout(timer);
  timer = setTimeout(update, 200);
}

form.addEventListener("submit", (event) => event.preventDefault());
form.addEventListener("input", (event) => {
  event.target.classList.remove("example");
  const loan = event.target.dataset.loan === "country" && $("[data-loan=borrowed]", event.target.closest(".loan"));
  if (loan && isExample(loan)) { // keep the example about the same size in the new currency
    const { per_usd } = countries.find((c) => c.code === event.target.value);
    loan.value = Number((loan.dataset.usd * per_usd).toPrecision(1));
  }
  const box = event.target.closest(".ticket");
  if (event.target.dataset.job === "country") countryChanged(box);
  if (event.target.dataset.job === "city") cityChanged(box);
  if (event.target.dataset.live) setRent(box);
  // They typed their own rent, so none of the three choices is true any more.
  if (event.target.dataset.cost === "rent") $$("[data-live]", box).forEach((radio) => { radio.checked = false; });
  if (event.target.name === "leave_from" && field.leave_from.value === field.leave_to.value) labelLeave();
  updateSoon();
});
// Tap an example and it's selected, so typing replaces it.
for (const name of ["focusin", "click"]) {
  form.addEventListener(name, (event) => { if (isExample(event.target)) event.target.select(); });
}
form.addEventListener("click", (event) => {
  if (!event.target.matches(".ticket .remove, .loan .remove")) return;
  const ticket = event.target.closest(".ticket");
  if (ticket) forgetJob($$(".ticket").indexOf(ticket));
  event.target.closest(".ticket, .loan").remove();
  if (ticket) labelJobs();
  else labelLoans();
  updateSoon();
});
$("#add-loan").addEventListener("click", () => { addLoan(); updateSoon(); });
$("#add-job").addEventListener("click", () => { addJob($$(".ticket").length === 1 ? START_JOBS[1] : THIRD_JOB); updateSoon(); });
$("#reset").addEventListener("click", () => {
  for (const input of $$(".sliders input")) input.value = input.defaultValue;
  updateSoon();
});
$("#download").addEventListener("click", async () => {
  try {
    const response = await send("/api/plan.pdf");
    if (!response.ok) return showError((await response.json()).error);
    const link = element("a");
    link.href = URL.createObjectURL(await response.blob());
    link.download = "my-debt-free-plan.pdf";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
  } catch {
    showError("The download didn't work. Check your internet and try again.");
  }
});
// Saving a plan. It stays in this browser and never goes to the server.

const SAVED = "my-plan";

// Every box and what it's called. Loans and tickets repeat, so those get a number too.
function everyBox() {
  const seen = {};
  return $$("input, select", form).filter((input) => !input.closest("#summary")).map((input) => {
    const kind = ["loan", "job", "cost", "live"].find((name) => name in input.dataset);
    const name = kind ? `${kind} ${input.dataset[kind]}` : input.name;
    seen[name] = (seen[name] ?? 0) + 1;
    return [`${name} ${seen[name]}`, input];
  });
}

const usesTick = (input) => ["checkbox", "radio"].includes(input.type);

function savePlan() {
  const answers = everyBox().map(([name, input]) => [name, usesTick(input) ? input.checked : input.value]);
  localStorage.setItem(SAVED, JSON.stringify({
    loans: $$(".loan").length,
    jobs: $$(".ticket").map((box) => ({ country: jobInput(box, "country").value, city: jobInput(box, "city").value })),
    picked, answers: Object.fromEntries(answers),
    examples: everyBox().filter(([, input]) => isExample(input)).map(([name]) => name),
  }));
}

function openPlan({ loans, jobs, picked: currency, answers, examples = [] }) {
  $("#loans").replaceChildren();
  $("#tickets").replaceChildren();
  for (let i = 0; i < loans; i++) addLoan();
  jobs.forEach(addJob); // fills in the cities, so the answers below have something to pick from
  for (const [name, input] of everyBox()) {
    input.classList.toggle("example", examples.includes(name));
    if (!(name in answers)) continue; // a box I added after they saved
    if (usesTick(input)) input.checked = answers[name];
    else input.value = answers[name];
  }
  picked = currency;
}

function openSaved() {
  try {
    const saved = JSON.parse(localStorage.getItem(SAVED));
    if (!saved) return false;
    openPlan(saved);
    return true;
  } catch (error) { // blocked, or not something we can read
    console.warn(error);
    return false;
  }
}

$("#save").addEventListener("click", () => {
  try {
    savePlan();
    $("#save-note").textContent = "Saved.";
    $("#forget").hidden = false;
  } catch {
    $("#save-note").textContent = "This browser won't let us save. Download the PDF instead.";
  }
});
$("#forget").addEventListener("click", () => {
  localStorage.removeItem(SAVED);
  $("#save-note").textContent = "Deleted.";
  $("#forget").hidden = true;
  $("#save").focus();
});

// The little explanations

const tip = $("#tip");

function showTip(word) {
  tip.textContent = word.dataset.tip;
  tip.hidden = false;
  word.setAttribute("aria-describedby", "tip");
  const at = word.getBoundingClientRect();
  const left = Math.min(at.left, document.documentElement.clientWidth - tip.offsetWidth - 12);
  const above = at.top - tip.offsetHeight - 10;
  tip.style.left = `${Math.max(left, 12)}px`;
  tip.style.top = `${above > 8 ? above : at.bottom + 10}px`;
}

function hideTip() {
  tip.hidden = true;
  $("[aria-describedby=tip]")?.removeAttribute("aria-describedby");
}

const termAt = (event) => event.target.closest?.("[data-tip]");
for (const name of ["mouseover", "focusin", "click"]) {
  document.addEventListener(name, (event) => {
    const word = termAt(event);
    if (name === "click" && word) event.preventDefault(); // most of these sit in a label, which would jump to its box
    if (word) showTip(word);
    else if (name === "click") hideTip();
  });
}
for (const name of ["mouseout", "focusout"]) document.addEventListener(name, (event) => { if (termAt(event)) hideTip(); });
document.addEventListener("keydown", (event) => { if (event.key === "Escape") hideTip(); });
addEventListener("scroll", hideTip, { passive: true });

// Hide the phone bar once you can see the answer yourself.
new IntersectionObserver(([entry]) => {
  $("#peek").hidden = entry.isIntersecting || entry.boundingClientRect.top < 0;
}).observe($("#answer"));

let lastWidth = innerWidth;
addEventListener("resize", () => {
  if (lastResult && innerWidth !== lastWidth) show(lastResult);
  lastWidth = innerWidth;
});

if (openSaved()) {
  $("#forget").hidden = false;
  $(".starter-note").textContent = "These are the numbers you saved in this browser.";
} else {
  $("#loans").replaceChildren();
  $("#tickets").replaceChildren();
  addLoan(START_LOAN);
  START_JOBS.forEach(addJob);
}
refresh();
update();
