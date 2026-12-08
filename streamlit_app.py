from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from analyst.orchestrator import FinancialAnalyst
from analyst.router import RoutingError
from analyst.safety import UnsafeSQLError
from seed_db import build_db

load_dotenv()

DB_PATH = "data/finance.db"
SOURCE_LABELS = {
    "router": "Keyword router",
    "llm-router": "Intent classifier (fixed SQL template)",
    "llm": "SQL agent (generated SQL, validated)",
}

st.set_page_config(page_title="Financial Analyst Workbench", layout="wide")

st.markdown(
    """
    <style>
    .block-container {padding-top: 2.2rem; max-width: 1100px;}
    #MainMenu, footer {visibility: hidden;}
    .result-box {border-left: 4px solid #1f4e79; padding: 0.5rem 1.1rem; margin: 0.4rem 0 1.2rem 0;}
    .result-box .label {font-size: 0.75rem; letter-spacing: 0.1em; text-transform: uppercase; opacity: 0.65;}
    .result-box .value {font-size: 1.5rem; font-weight: 600; line-height: 1.5;}
    </style>
    """,
    unsafe_allow_html=True,
)

if not Path(DB_PATH).exists():
    build_db(DB_PATH)


@st.cache_resource
def get_analyst():
    return FinancialAnalyst(DB_PATH, narrate=True, classify=True)


analyst = get_analyst()


def build_trace(outcome, ans=None):
    if outcome == "success":
        execution = f"Read-only connection, {len(ans.rows)} row(s) returned"
        if ans.repairs:
            execution += f", query corrected {ans.repairs}x"
        rows = [
            ("Interpretation", f"Handled by: {SOURCE_LABELS.get(ans.source, ans.source)}"),
            ("SQL validation", "Passed (single read-only SELECT statement)"),
            ("Execution", execution),
        ]
    elif outcome == "blocked":
        rows = [("Interpretation", "Completed"), ("SQL validation", "Rejected"),
                ("Execution", "Not executed")]
    elif outcome == "declined":
        rows = [("Interpretation", "Request declined"), ("SQL validation", "Not reached"),
                ("Execution", "Not executed")]
    else:
        rows = [("Interpretation", "Completed"), ("SQL validation", "Passed"),
                ("Execution", "Failed")]
    return pd.DataFrame(rows, columns=["Stage", "Outcome"])


def show_trace(outcome, ans=None):
    st.table(build_trace(outcome, ans).set_index("Stage"))


# ---------------- Header ----------------
st.title("Financial Analyst Workbench")
st.caption(
    "Synthetic revenue, expense and cash flow data, January to June 2026. "
    "All queries run on a read-only connection."
)

with st.form("query_form"):
    question = st.text_input(
        "Question",
        placeholder="Enter a question about revenue, expenses, profit or cash flow",
        label_visibility="collapsed",
    )
    submitted = st.form_submit_button("Run analysis", type="primary")

# ---------------- Result ----------------
if submitted:
    if not question.strip():
        st.info("Enter a question to begin.")
    else:
        try:
            ans = analyst.ask(question)
        except RoutingError as e:
            st.warning(f"Request not processed. {e}")
            show_trace("declined")
        except UnsafeSQLError as e:
            st.error(f"Request rejected by the SQL validator. {e} No query was executed.")
            show_trace("blocked")
        except Exception as e:
            st.error(f"Execution error ({type(e).__name__}): {e}")
            show_trace("failed")
        else:
            tab_result, tab_query = st.tabs(["Result", "Query and trace"])

            with tab_result:
                st.markdown(
                    f'<div class="result-box"><div class="label">Result</div>'
                    f'<div class="value">{ans.text}</div></div>',
                    unsafe_allow_html=True,
                )
                if ans.narrative:
                    st.write(ans.narrative)
                if ans.chart_path:
                    st.image(ans.chart_path)
                if ans.rows:
                    df = pd.DataFrame(ans.rows, columns=ans.columns)
                    st.dataframe(df, width="stretch", hide_index=True)
                st.caption("Include the word chart or plot in a question to generate a chart.")

            with tab_query:
                st.markdown("**Request trace**")
                show_trace("success", ans)
                st.markdown("**SQL executed**")
                st.code(" ".join(ans.sql.split()), language="sql")

# ---------------- Sidebar (rendered last so it includes the newest request) ----------------
with st.sidebar:
    st.subheader("System")
    gen = analyst.sql_generator
    if gen is None:
        st.write("Mode: keyword router only (no API key configured)")
    else:
        st.write(f"Mode: intent classifier and SQL agent ({getattr(gen, 'model', 'LLM')})")
    st.write("Database access: read-only")
    st.write("Retry limit: 3 attempts, transient errors only")
    st.write("SQL correction limit: 2 attempts")

    st.subheader("Audit log")
    if analyst.audit.entries:
        log = pd.DataFrame(list(reversed(analyst.audit.entries)))
        log = log[["time", "status", "source", "question", "sql", "detail"]]
        log.columns = ["Time", "Status", "Source", "Question", "SQL", "Detail"]
        st.dataframe(log, width="stretch", hide_index=True)
    else:
        st.caption("No requests recorded in this session.")