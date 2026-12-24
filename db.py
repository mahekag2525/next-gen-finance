"""Loads the tax, living cost and exchange rate data from SQL."""

import sqlite3
from pathlib import Path

DATA = Path(__file__).parent / "data"


def connect():
    """Build the database in memory. It is small and read-only, so there is no file to keep."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    for name in ("schema.sql", "seed.sql"):
        conn.executescript((DATA / name).read_text(encoding="utf-8"))
    return conn


def list_countries(conn):
    return [dict(row) for row in conn.execute("SELECT * FROM countries ORDER BY rowid")]


def list_cities(conn):
    return [dict(row) for row in conn.execute("SELECT * FROM cities ORDER BY rowid")]


def get_country(conn, code):
    row = conn.execute("SELECT * FROM countries WHERE code = ?", (code,)).fetchone()
    return dict(row) if row else None


def get_place(conn, country_code, city_id):
    """A city with its country and every tax rule that applies there, or None if we don't have it."""
    row = conn.execute(
        """
        SELECT c.id, c.name AS city, c.airport, c.country, c.state,
               n.name AS country_name, n.currency, n.symbol, n.per_usd, n.yearly_swing, n.max_salary, n.step, n.tax_year,
               COALESCE(s.deduction, 0) AS state_deduction, COALESCE(s.credit, 0) AS state_credit
        FROM cities c
        JOIN countries n ON n.code = c.country
        LEFT JOIN states s ON s.code = c.state
        WHERE c.id = ? AND c.country = ?
        """,
        (city_id, country_code),
    ).fetchone()
    if row is None:
        return None

    place = dict(row)
    region = {"US": f"US-{place['state']}", "CA": "CA-ON", "IE": "IE-USC"}.get(country_code)
    place["brackets"] = _brackets(conn, country_code)
    place["region_brackets"] = _brackets(conn, region)
    place["city_brackets"] = _brackets(conn, city_id)
    place["payroll"] = [
        dict(tax)
        for tax in conn.execute(
            "SELECT * FROM payroll_taxes WHERE scope IN (?, ?, ?) ORDER BY rowid",
            (country_code, region, city_id),
        )
    ]
    return place


def _brackets(conn, scope):
    rows = conn.execute(
        "SELECT floor, rate FROM tax_brackets WHERE scope = ? ORDER BY floor", (scope,)
    )
    return [(row["floor"], row["rate"]) for row in rows]
