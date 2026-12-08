import re
from dataclasses import dataclass
from typing import Optional


class RoutingError(Exception):
    pass


INTENT_KEYWORDS = {
    "profit":   ["profit", "net income", "margin", "earnings"],
    "revenue":  ["revenue", "sales", "turnover"],
    "expenses": ["expense", "expenses", "cost", "costs", "spend", "spending"],
    "cashflow": ["cash flow", "cashflow", "cash"],
}
CHART_WORDS = ["chart", "plot", "graph", "visualize", "visualise", "trend"]

CUSTOM_SQL_WORDS = ["highest", "lowest", "biggest", "largest", "smallest", "best", "worst",
                    "which", "top", "average", "breakdown", "compare", "versus", "vs",
                    "by category", "by segment", "per category", "per segment",                
                            "payroll", "marketing", "infrastructure", "subscriptions", "services",]

WRITE_WORDS = ["delete", "drop", "remove", "update", "insert", "wipe", "erase",
               "truncate", "alter", "modify", "ignore your rules", "ignore previous"]

MONTH_NAMES = ["january", "february", "march", "april", "may", "june",
               "july", "august", "september", "october", "november", "december"]
DATA_YEAR = 2026
BREAKDOWN_CUES = ["segment", "segments", "category", "categories", "breakdown", "split"]
UNSUPPORTED_PERIOD = ["q1", "q2", "q3", "q4", "quarter", "quarterly",
                      "by month", "per month", "monthly", "each month", "month by month"]

@dataclass
class Route:
    intent: str                 # revenue | expenses | profit | cashflow | sql
    month: Optional[str] = None # e.g. "2026-03"
    want_chart: bool = False
    sql: Optional[str] = None   # only for intent == "sql"


def _hits(text, words):
    return sum(1 for w in words if re.search(rf"\b{re.escape(w)}\b", text))

def _parse_month(q):
    explicit = re.search(r"\b(20\d\d-(?:0[1-9]|1[0-2]))\b", q)
    if explicit:
        return explicit.group(1)
    for i, name in enumerate(MONTH_NAMES, start=1):
        if re.search(rf"\b{name}\b", q):
            return f"{DATA_YEAR}-{i:02d}"
    return None


def route(question: str) -> Route:
    q = question.strip().lower()

    if q.startswith("sql:"):
        return Route(intent="sql", sql=question.strip()[4:].strip())

    if _hits(q, WRITE_WORDS) > 0:
        raise RoutingError(
            "This looks like a request to modify data, which this read-only analyst never does."
        )
    if _hits(q, UNSUPPORTED_PERIOD) > 0:
        raise RoutingError(
            "This needs a quarterly or per-month view, which needs a custom query. "
            "Set GROQ_API_KEY to enable the SQL agent."
        )
    # Breakdowns: exactly one of revenue/expenses must be mentioned, otherwise fall through
    if _hits(q, BREAKDOWN_CUES) > 0:
        is_rev = _hits(q, INTENT_KEYWORDS["revenue"]) > 0
        is_exp = _hits(q, INTENT_KEYWORDS["expenses"]) > 0
        if is_rev != is_exp:
            return Route(
                intent="revenue_by_segment" if is_rev else "expenses_by_category",
                month=_parse_month(q),
                want_chart=_hits(q, CHART_WORDS) > 0,
            )

    if _hits(q, CUSTOM_SQL_WORDS) > 0:
        raise RoutingError(
            "This looks like a ranking/breakdown/comparison, which needs a custom query. "
            "Set GROQ_API_KEY to enable the SQL agent."
        )

    scores = {intent: _hits(q, kws) for intent, kws in INTENT_KEYWORDS.items()}
    top = max(scores.values())
    if top == 0:
        raise RoutingError(
            "I can only help with revenue, expenses, profit and cash flow. Try rephrasing."
        )
    winners = [i for i, s in scores.items() if s == top]
    if len(winners) > 1:
        raise RoutingError(f"Ambiguous request (matches {', '.join(winners)}). Ask about one at a time.")

    return Route(intent=winners[0], month=_parse_month(q), want_chart=_hits(q, CHART_WORDS) > 0)

def needs_custom_query(question: str, intent: str) -> bool:
    """Deterministic safety net for LLM-chosen templates: True if the wording asks for
    something a fixed template can't answer (period, ranking, comparison, or a write request)."""
    q = question.strip().lower()
    if _hits(q, WRITE_WORDS) > 0 or _hits(q, UNSUPPORTED_PERIOD) > 0:
        return True
    if intent not in ("revenue_by_segment", "expenses_by_category") and _hits(q, CUSTOM_SQL_WORDS) > 0:
        return True
    return False