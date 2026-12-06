#our synthetic data
import sqlite3
from pathlib import Path

MONTHS = [f"2026-{m:02d}" for m in range(1, 7)]

SUBSCRIPTIONS = [10000, 11000, 12000, 13000, 14000, 15000]  # = 75,000
SERVICES      = [4000, 4500, 5000, 5500, 6000, 6500]        # = 31,500
PAYROLL       = [8000] * 6                                  # = 48,000
MARKETING     = [2000, 2500, 3000, 3500, 4000, 4500]        # = 19,500
INFRA         = [1500] * 6                                  # = 9,000
CASH_INFLOW   = [13000, 15000, 17000, 18500, 20000, 22000]  # = 105,500 (collections lag revenue)
CASH_OUTFLOW  = [11500, 12000, 12500, 13000, 13500, 14000]  # = 76,500


def build_db(path="data/finance.db"):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()

    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE revenue  (id INTEGER PRIMARY KEY, month TEXT, segment TEXT,  amount INTEGER);
        CREATE TABLE expenses (id INTEGER PRIMARY KEY, month TEXT, category TEXT, amount INTEGER);
        CREATE TABLE cashflow (id INTEGER PRIMARY KEY, month TEXT, inflow INTEGER, outflow INTEGER);
    """)
    for i, m in enumerate(MONTHS):
        conn.execute("INSERT INTO revenue (month, segment, amount) VALUES (?,?,?)", (m, "subscriptions", SUBSCRIPTIONS[i]))
        conn.execute("INSERT INTO revenue (month, segment, amount) VALUES (?,?,?)", (m, "services", SERVICES[i]))
        conn.execute("INSERT INTO expenses (month, category, amount) VALUES (?,?,?)", (m, "payroll", PAYROLL[i]))
        conn.execute("INSERT INTO expenses (month, category, amount) VALUES (?,?,?)", (m, "marketing", MARKETING[i]))
        conn.execute("INSERT INTO expenses (month, category, amount) VALUES (?,?,?)", (m, "infrastructure", INFRA[i]))
        conn.execute("INSERT INTO cashflow (month, inflow, outflow) VALUES (?,?,?)", (m, CASH_INFLOW[i], CASH_OUTFLOW[i]))
    conn.commit()
    conn.close()
    return path


if __name__ == "__main__":
    print(f"Created {build_db()}")