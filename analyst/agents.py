from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .router import Route
from .safety import connect_readonly, validate_sql, with_retries

# Templated SQL per intent. :m is an optional month filter.
SQL = {
    "revenue": """SELECT month, SUM(amount) AS value FROM revenue
                  WHERE (:m IS NULL OR month = :m) GROUP BY month ORDER BY month""",
    "expenses": """SELECT month, SUM(amount) AS value FROM expenses
                   WHERE (:m IS NULL OR month = :m) GROUP BY month ORDER BY month""",
    "profit": """SELECT r.month AS month, r.rev - e.exp AS value
                 FROM (SELECT month, SUM(amount) AS rev FROM revenue  GROUP BY month) r
                 JOIN (SELECT month, SUM(amount) AS exp FROM expenses GROUP BY month) e
                   ON e.month = r.month
                 WHERE (:m IS NULL OR r.month = :m) ORDER BY r.month""",
    "cashflow": """SELECT month, inflow - outflow AS value FROM cashflow
                   WHERE (:m IS NULL OR month = :m) ORDER BY month""",
    "revenue_by_segment": """SELECT segment AS label, SUM(amount) AS value FROM revenue
                             WHERE (:m IS NULL OR month = :m)
                             GROUP BY segment ORDER BY value DESC""",
    "expenses_by_category": """SELECT category AS label, SUM(amount) AS value FROM expenses
                               WHERE (:m IS NULL OR month = :m)
                               GROUP BY category ORDER BY value DESC""",
}


@dataclass
class Analysis:
    sql: str
    columns: list
    rows: list
    total: Optional[int] = None  # only for templated intents


class AnalysisAgent:
    def __init__(self, db_path="data/finance.db"):
        self.db_path = db_path

    def execute(self, sql, params=None):
        safe = validate_sql(sql)  # raises UnsafeSQLError before touching the DB

        def _run():
            conn = connect_readonly(self.db_path)
            try:
                cur = conn.execute(safe, params or {})
                cols = [d[0] for d in cur.description]
                return safe, cols, cur.fetchall()
            finally:
                conn.close()

        return with_retries(_run)  # max 3 attempts, transient errors only

    def analyse(self, route: Route) -> Analysis:
        if route.intent == "sql":
            sql, cols, rows = self.execute(route.sql)
            return Analysis(sql, cols, rows)
        sql, cols, rows = self.execute(SQL[route.intent], {"m": route.month})
        return Analysis(sql, cols, rows, total=sum(r[1] for r in rows))

TITLES = {
    "revenue_by_segment": "Revenue by segment",
    "expenses_by_category": "Expenses by category",
}
    
class VizAgent:

    def chart(self, intent: str, analysis: Analysis, out_dir="outputs") -> str:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        months = [r[0] for r in analysis.rows]
        values = [r[1] for r in analysis.rows]
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.bar(months, values)
        ax.set_title(TITLES.get(intent, f"{intent.capitalize()} by month"))
        ax.set_ylabel("USD")
        fig.tight_layout()

        Path(out_dir).mkdir(parents=True, exist_ok=True)
        path = Path(out_dir) / f"{intent}_chart.png"
        fig.savefig(path)
        plt.close(fig)
        return str(path)