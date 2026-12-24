CREATE TABLE countries (
    code       TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    currency   TEXT NOT NULL,
    symbol     TEXT NOT NULL,
    per_usd    REAL NOT NULL,     -- how much of this currency one US dollar buys
    yearly_swing REAL NOT NULL,   -- how many % it usually moves against the dollar in a year
    tax_year   TEXT NOT NULL,
    max_salary INTEGER NOT NULL,  -- the highest salary people can type
    step       INTEGER NOT NULL,  -- how finely we search for a salary
    typical    INTEGER NOT NULL   -- only fills the box when you pick the country
);

-- US states. Other countries have one set of rules each.
CREATE TABLE states (
    code      TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    deduction REAL NOT NULL DEFAULT 0,  -- standard deduction plus exemption, single person
    credit    REAL NOT NULL DEFAULT 0   -- taken off the tax itself
);

-- Costs are per month, for one person, in the country's own currency.
CREATE TABLE cities (
    id        TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    airport   TEXT NOT NULL,             -- the big letters on the ticket
    country   TEXT NOT NULL REFERENCES countries(code),
    state     TEXT REFERENCES states(code),
    rent      INTEGER,                   -- NULL means the person has to type it
    food      INTEGER NOT NULL,
    transport INTEGER NOT NULL,
    health    INTEGER NOT NULL,
    other     INTEGER NOT NULL
);

-- scope is a country ('DE'), a US state ('US-CA') or a city ('new-york')
CREATE TABLE tax_brackets (
    scope TEXT NOT NULL,
    floor REAL NOT NULL,   -- the rate applies to income above this
    rate  REAL NOT NULL,
    PRIMARY KEY (scope, floor)
);

-- Flat taxes on the whole salary, such as Social Security or a city wage tax
CREATE TABLE payroll_taxes (
    scope      TEXT NOT NULL,
    name       TEXT NOT NULL,
    rate       REAL NOT NULL,
    wage_floor REAL NOT NULL DEFAULT 0,
    wage_cap   REAL,                       -- NULL means no cap
    is_fica    INTEGER NOT NULL DEFAULT 0, -- F-1 students skip these for 5 calendar years
    PRIMARY KEY (scope, name, wage_floor)
);
