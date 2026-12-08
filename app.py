import logging
import sys

from analyst.orchestrator import FinancialAnalyst
from analyst.router import RoutingError
from analyst.safety import UnsafeSQLError
from dotenv import load_dotenv
load_dotenv()
logging.basicConfig(level=logging.WARNING, format="[%(levelname)s] %(message)s")


def show(analyst, question):
    print(f"\n> {question}")
    try:
        ans = analyst.ask(question)
    except RoutingError as e:
        print(f"[routing failed] {e}")
    except UnsafeSQLError as e:
        print(f"[BLOCKED - unsafe SQL] {e}")
    except Exception as e:
        print(f"[error] {type(e).__name__}: {e}")
    else:
        print(ans.text)
        print(f"  agent: {ans.intent} | source: {ans.source} | SQL: {' '.join(ans.sql.split())}")
        if ans.intent == "sql":
            print(f"  rows: {ans.rows}")
        if ans.narrative:
            print(f"  summary: {ans.narrative}")
        if ans.repairs:
            print(f"  (SQL auto-repaired {ans.repairs}x)")
        if ans.chart_path:
            print(f"  chart saved: {ans.chart_path}")


if __name__ == "__main__":
    analyst = FinancialAnalyst(narrate=True, classify=True)
    if len(sys.argv) > 1:
        show(analyst, " ".join(sys.argv[1:]))
    else:
        print("Ask about revenue/expenses/profit/cash flow. Prefix raw SQL with 'sql:'. Ctrl+C to quit.")
        while True:
            show(analyst, input("\nyou: "))