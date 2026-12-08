import sqlite3
from dataclasses import dataclass
from typing import Optional

from .agents import AnalysisAgent, VizAgent
from .audit import AuditLog
from .llm import GroqSQLGenerator, numbers_grounded
from .router import Route, RoutingError, needs_custom_query, route
from .safety import UnsafeSQLError, is_transient

LABELS = {"revenue": "Total revenue", "expenses": "Total expenses",
          "profit": "Net profit", "cashflow": "Net cash flow",
          "revenue_by_segment": "Total revenue", "expenses_by_category": "Total expenses"}
BREAKDOWNS = {"revenue_by_segment", "expenses_by_category"}
MAX_REPAIRS = 2   # separate from the 3-attempt transient retry cap in safety.py


@dataclass
class Answer:
    intent: str
    sql: str
    text: str
    rows: list
    total: Optional[int] = None
    chart_path: Optional[str] = None
    source: str = "router"   # "router" or "llm"
    repairs: int = 0
    narrative: Optional[str] = None
    columns: Optional[list] = None


class FinancialAnalyst:
    def __init__(self, db_path="data/finance.db", sql_generator=None, audit=None,
                 use_llm=True, narrate=False, classify=False):
        self.analysis_agent = AnalysisAgent(db_path)
        self.viz_agent = VizAgent()
        self.audit = audit if audit is not None else AuditLog()
        if sql_generator is None and use_llm:
            gen = GroqSQLGenerator()
            sql_generator = gen if gen.available else None
        self.sql_generator = sql_generator
        self.narrate = narrate
        self.classify = classify      # off by default, so tests stay offline and deterministic
        self._last_sql = None
        self._source = "router"

    def ask(self, question: str, out_dir="outputs") -> Answer:
        self._source, self._last_sql, repairs = "router", None, 0
        try:
            r = self._plan(question)              # a Route, or None = LLM must write custom SQL
            if r is None:
                self._source = "llm"
                r, a, repairs = self._run_llm(question)
            else:
                self._last_sql = r.sql
                a = self.analysis_agent.analyse(r)   # validator + read-only DB + retries
            ans = self._build_answer(r, a, self._source, out_dir)
        except RoutingError as e:
            self.audit.record(question, "routing_failed", self._source, self._last_sql, str(e))
            raise
        except UnsafeSQLError as e:
            self.audit.record(question, "blocked", self._source, self._last_sql, str(e))
            raise
        except Exception as e:
            self.audit.record(question, "error", self._source, self._last_sql, f"{type(e).__name__}: {e}")
            raise

        ans.repairs = repairs
        ans.columns = a.columns
        if self.narrate and self._source == "llm":
            ans.narrative = self._narrate(question, a)
        self.audit.record(question, "allowed", self._source, ans.sql,
                          f"repaired {repairs}x" if repairs else "")
        return ans

    def _plan(self, question):
        """LLM classifier proposes, deterministic guard disposes, keyword router is the fallback."""
        if (self.classify and self.sql_generator is not None
                and hasattr(self.sql_generator, "classify")
                and not question.strip().lower().startswith("sql:")):
            planned = None
            try:
                planned = self.sql_generator.classify(question)
            except RoutingError:                  # classifier said out_of_scope
                self._source = "llm-router"
                raise
            except Exception:
                pass                              # API down / junk JSON -> keyword fallback below
            if planned is not None:
                if planned.intent == "custom_sql" or needs_custom_query(question, planned.intent):
                    return None
                self._source = "llm-router"
                return planned
        try:
            return route(question)
        except RoutingError:
            if self.sql_generator is None:
                raise
            return None
        
    def _run_llm(self, question):
        """LLM writes SQL -> validate -> run read-only. Safe-but-broken SQL goes back for repair."""
        sql = self.sql_generator(question)
        repairs = 0
        while True:
            self._last_sql = sql
            r = Route(intent="sql", sql=sql)
            try:
                return r, self.analysis_agent.analyse(r), repairs
            except sqlite3.OperationalError as e:
                # UnsafeSQLError is a ValueError, so it is never caught here (never repaired)
                if is_transient(e) or "not authorized" in str(e).lower() or repairs >= MAX_REPAIRS:
                    raise
                repairs += 1
                sql = self.sql_generator(question, previous_sql=sql, error=str(e))

    def _narrate(self, question, a):
        """Optional plain-English summary. Dropped if it contains numbers not in the result."""
        if not hasattr(self.sql_generator, "narrate"):
            return None
        try:
            text = self.sql_generator.narrate(question, a.columns, a.rows)
        except Exception:
            return None   # narration is optional, never break the answer
        return text if text and numbers_grounded(text, question, a.rows) else None

    def _build_answer(self, r, a, source, out_dir):
        if r.intent == "sql":
            note = " (SQL generated by LLM, validated, run read-only)" if source == "llm" else ""
            return Answer("sql", a.sql, f"{len(a.rows)} row(s) returned{note}.", a.rows, source=source)

        scope = r.month or "all months"
        if not a.rows:
            return Answer(r.intent, a.sql, f"No data for {scope}.", [], 0, source=source)

        text = f"{LABELS[r.intent]} for {scope}: ${a.total:,}"
        if r.intent in BREAKDOWNS:
            text += " (" + ", ".join(f"{row[0]} ${row[1]:,}" for row in a.rows) + ")"
        chart = self.viz_agent.chart(r.intent, a, out_dir) if r.want_chart else None
        return Answer(r.intent, a.sql, text, a.rows, a.total, chart, source)