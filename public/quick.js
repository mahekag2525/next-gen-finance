// The quick start: one question at a time. At the end it fills in the real form, so there's only one
// calculator. Everything here uses the helpers in app.js, which loads first.

const quick = $("#quick");
let said = {}; // their answers so far
let past = []; // the questions they've seen, for the Back button

// Only places where we already know the rent, so nobody gets stuck on a missing number.
const knownCities = (code) => cities.filter((c) => c.country === code && c.rent !== null);
const knownCountries = countries.filter((c) => knownCities(c.code).length);
const countryOf = (code) => countries.find((c) => c.code === code);
const usualRate = () => (said.currency === "IN" ? 10 : 6);
const worksInUS = () => [said.first, said.second].some((place) => place?.country === "US");

function choices(options, name) {
  return options.map(([value, text]) => {
    const button = element("button", "choice", text);
    button.type = "button";
    button.addEventListener("click", () => { said[name] = value; next(); });
    return button;
  });
}

function numberBox(label, start, max, low = 0) {
  const input = element("input");
  Object.assign(input, { type: "number", inputMode: "decimal", value: start ?? "", placeholder: label });
  input.setAttribute("aria-label", label);
  input.read = () => {
    const value = Number(input.value);
    if (input.value === "" || !(value >= low && value <= max)) throw new Error("Type a number. A rough guess is fine.");
    return value;
  };
  return input;
}

function picker(label, options, start) {
  const select = element("select");
  select.setAttribute("aria-label", label);
  select.append(...options.map(([value, text]) => option(value, text)));
  if (start) select.value = start;
  return select;
}

// Country and city. Picking a country changes the cities.
function askPlace(name, start) {
  const now = said[name] ?? start;
  const country = picker("Country", knownCountries.map((c) => [c.code, c.name]), now.country);
  const city = picker("City", []);
  const fill = () => city.replaceChildren(...knownCities(country.value).map((c) => option(c.id, c.name)));
  fill();
  city.value = now.city;
  country.addEventListener("input", fill);
  return {
    boxes: [country, city],
    save: () => {
      if (said[name]?.country !== country.value) delete said[`${name}_pay`]; // it was in other money
      said[name] = { country: country.value, city: city.value };
    },
  };
}

function askPay(name) {
  const { typical, symbol } = countryOf(said[name].country);
  const pay = numberBox("Pay a year", said[`${name}_pay`], Infinity, 1);
  return {
    boxes: [element("b", "symbol", symbol), pay],
    save: () => { said[`${name}_pay`] = pay.read(); },
    unsure: [`Not sure, use ${money(typical, symbol)}`, () => { said[`${name}_pay`] = typical; }],
  };
}

const cityName = (place) => cities.find((c) => c.id === place.city).name;

// Each question says which part it's in, when to ask it, what to ask, and how to save the answer.
const QUESTIONS = [
  {
    part: 0,
    ask: () => "How much will you borrow for college?",
    help: "For all your years together. A guess is fine.",
    show: () => {
      const currency = picker("Currency", oneOfEachCurrency.map((c) => [c.code, c.currency]), said.currency ?? "IN");
      const amount = numberBox("Amount", said.borrowed || "", 100_000_000, 1);
      return {
        boxes: [currency, amount],
        save: () => { Object.assign(said, { borrowed: amount.read(), currency: currency.value }); },
        unsure: ["I don't have a loan", () => { Object.assign(said, { borrowed: 0, currency: currency.value }); }],
      };
    },
  },
  {
    part: 0,
    when: () => said.borrowed > 0,
    ask: () => "What's the interest on it?",
    help: "The extra the bank charges you every year. It's in your loan letter.",
    show: () => {
      const rate = numberBox("Interest a year", said.rate, 30);
      return {
        boxes: [rate, element("b", "symbol", "%")],
        save: () => { said.rate = rate.read(); },
        unsure: [`Not sure, use ${usualRate()}%`, () => { said.rate = usualRate(); }],
      };
    },
  },
  {
    part: 0,
    ask: () => "When do you finish college?",
    show: () => {
      const year = new Date().getFullYear();
      return { boxes: choices([0, 1, 2, 3, 4, 5].map((n) => [year + n, String(year + n)]), "finish") };
    },
  },
  { part: 1, ask: () => "Where could you work?", show: () => askPlace("first", { country: "US", city: "chicago" }) },
  { part: 1, ask: () => `What would ${cityName(said.first)} pay a year?`, help: "Before tax.", show: () => askPay("first") },
  {
    part: 1,
    ask: () => "Where else could you work?",
    show: () => ({
      ...askPlace("second", { country: "IN", city: "bengaluru" }),
      unsure: ["Just the one place", () => { delete said.second; }],
    }),
  },
  {
    part: 1,
    when: () => said.second,
    ask: () => `What would ${cityName(said.second)} pay a year?`,
    help: "Before tax.",
    show: () => askPay("second"),
  },
  {
    part: 2,
    ask: () => "Who would you live with?",
    help: "Rent is usually the biggest bill.",
    show: () => ({ boxes: choices([["1", "Alone"], ["0.6", "A roommate"], ["0", "Family"]], "live") }),
  },
  {
    part: 2,
    when: worksInUS,
    ask: () => "In the US, you'd be",
    show: () => ({
      boxes: choices([["f1_india", "A student from India"], ["f1_other", "A student from another country"],
        ["resident", "A citizen or resident"]], "visa"),
    }),
  },
  {
    part: 2,
    when: () => worksInUS() && said.visa !== "resident",
    ask: () => "Is your degree STEM?",
    help: "Science, tech, engineering or math. It can give you 3 years to work in the US, not 1.",
    show: () => ({ boxes: choices([["yes", "Yes"], ["no", "No"], ["no", "Not sure"]], "stem") }),
  },
];

function markPart(part) {
  $$("#quick-steps li").forEach((step, i) => {
    step.classList.toggle("on", i <= part);
    if (i === part) step.setAttribute("aria-current", "step");
    else step.removeAttribute("aria-current");
  });
}

const wanted = (question) => !question.when || question.when();

function next() {
  const at = past.length ? past.at(-1) : -1;
  const following = QUESTIONS.findIndex((question, i) => i > at && wanted(question));
  if (following < 0) return finish();
  past.push(following);
  draw();
}

function draw() {
  const question = QUESTIONS[past.at(-1)];
  const { boxes, save, unsure } = question.show();
  const body = $("#quick-body");
  const heading = element("h2", "", question.ask());
  heading.tabIndex = -1;
  const row = element("div", save ? "quick-row" : "quick-choices");
  row.append(...boxes);
  const problem = element("p", "quick-problem");
  problem.setAttribute("role", "alert");
  body.replaceChildren(heading, ...(question.help ? [element("p", "under", question.help)] : []), row, problem);

  const buttons = element("div", "quick-buttons");
  if (save) {
    const go = element("button", "main-button", "Next");
    go.type = "submit";
    buttons.append(go);
  }
  if (unsure) {
    const skip = element("button", "", unsure[0]);
    skip.type = "button";
    skip.addEventListener("click", () => { unsure[1](); next(); });
    buttons.append(skip);
  }
  body.append(buttons);
  $("#quick-form").onsubmit = (event) => {
    event.preventDefault();
    if (!save) return;
    try {
      save();
      next();
    } catch (error) {
      problem.textContent = error.message;
      $("input", row)?.focus();
    }
  };
  $("#quick-back").hidden = past.length < 2;
  markPart(question.part);
  heading.focus();
}

// Puts the answers in the real form and lets app.js do the maths.
function fillForm() {
  picked = null;
  $("#loans").replaceChildren();
  $("#tickets").replaceChildren();
  addLoan({ country: said.currency, borrowed: said.borrowed, rate_pct: said.rate ?? 0 });
  field.finish_year.value = said.finish;
  field.finish_month.value = 5;
  for (const name of ["first", "second"]) {
    if (!said[name]) continue;
    addJob(said[name]);
    const box = $$(".ticket").at(-1);
    jobInput(box, "salary").value = said[`${name}_pay`];
    $(`[data-live="${said.live}"]`, box).checked = true;
    setRent(box);
  }
  if (worksInUS()) {
    field.visa.value = said.visa;
    field.first_year.value = said.finish - 4;
    if (said.visa !== "resident") field.stem.value = said.stem;
  }
  for (const input of $$(".example", form)) input.classList.remove("example"); // these are their answers now
  $("#reset").click(); // old "what if" changes would mix with the new answers
}

async function finish() {
  fillForm();
  await update();
  const body = $("#quick-body");
  const heading = element("h2");
  heading.append(...($("#error").hidden ? $("#headline") : $("#error")).cloneNode(true).childNodes);
  heading.tabIndex = -1;
  const list = element("ul", "quick-dates");
  if ($("#error").hidden) {
    const names = jobNames();
    const { goal_years: years, futures } = lastResult;
    $$(".ticket .date").forEach((date, i) => {
      const item = element("li");
      item.style.setProperty("--key", COLORS[i]);
      item.append(names[i], element("strong", "", date.textContent));
      const chance = futures?.jobs[i].by_year[years - 1];
      if (chance !== undefined) item.append(element("span", "", `${percent(chance)} of 1,000 tries got there in ${years} years`));
      list.append(item);
    });
  }
  const { futures: tries, jobs: worked } = lastResult ?? {};
  const note = tries ? leftOut(lastResult, Math.max(worked.findIndex((job) => job.visa_until), 0), true) : "You can change them in the full plan.";
  const open = element("button", "main-button", "See the full plan");
  open.type = "button";
  open.addEventListener("click", () => {
    quick.close();
    $("#answer").scrollIntoView();
  });
  const again = element("button", "", "Start again");
  again.type = "button";
  again.addEventListener("click", start);
  const buttons = element("div", "quick-buttons");
  buttons.append(open, again);
  body.replaceChildren(heading, list,
    element("p", "under", `We guessed your rent, food and raises. ${note}`), buttons);
  markPart(3);
  past.push(QUESTIONS.length); // so Back goes to the last question
  $("#quick-back").hidden = false;
  heading.focus();
}

function start() {
  said = {};
  past = [];
  if (!quick.open) quick.showModal();
  next();
}

$("#quick-start").addEventListener("click", start);
$("#quick-back").addEventListener("click", () => { past.pop(); draw(); });
$("#quick-close").addEventListener("click", () => quick.close());

// So you can send someone straight to it: the site's address with #quick at the end
if (location.hash === "#quick") start();
