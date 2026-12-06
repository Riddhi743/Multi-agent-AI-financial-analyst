# Multi-Agent AI Financial Analyst

Small prototype: ask questions in plain English about **synthetic** revenue, expenses and
cash-flow data. A router sends each request to a specialised agent; SQL is validated and
run on a read-only connection.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python seed_db.py                  # creates data/finance.db (synthetic, no real data)
python app.py "What is total revenue?"
python app.py                      # interactive mode
python -m pytest -v
streamlit run streamlit_app.py     # web UI
```
No API keys, no paid services. Everything runs locally.

## Architecture
```mermaid
flowchart LR
    U[User question] --> R[Router agent<br/>keyword scoring]
    R -->|intent matched| A[Analysis agent<br/>templated SQL]
    R -->|no match / ambiguous| L[LLM SQL agent<br/>Groq, temperature 0]
    L -->|OUT_OF_SCOPE| E1[RoutingError]
    L -->|generated SQL| V
    A --> V{SQL validator<br/>SELECT-only, single statement}
    V -->|unsafe| E2[UnsafeSQLError - blocked]
    V -->|ok| D[(SQLite read-only<br/>+ authorizer)]
    D -->|transient error| T[Retry max 3]
    T --> D
    D --> O[Answer]
    O -->|chart requested| Z[Viz agent<br/>matplotlib]
    O --> G[(Audit log)]
```

**Safety layers**
1. `validate_sql`: rejects non-SELECT, multiple statements, comments, forbidden keywords.
2. Read-only connection (`mode=ro`) plus a SQLite authorizer that denies everything except reads.
3. `with_retries`: max 3 attempts total, only for locked/busy errors. Validation and routing errors are never retried.

## Data
Tables `revenue`, `expenses`, `cashflow`, Jan-Jun 2026, integer USD (no float rounding).
Known totals: revenue 106,500 | expenses 76,500 | profit 30,000 | net cash flow 29,000.

## Tests and results
`python -m pytest -v`

```
<paste your actual pytest output here>
```
Covers: known totals (all four metrics + monthly filters), destructive SQL rejection
(DROP/DELETE/UPDATE/INSERT/ATTACH/PRAGMA/CREATE/stacked statements), DB-level read-only
enforcement, retry bounds (recover on 3rd attempt, stop at 3, cap can't exceed 3, no retry
on non-transient errors), routing failures (out-of-scope and ambiguous).


## Limitations
- Router is keyword-based: no synonyms beyond a small list, no multi-intent questions.
- "Cash flow" is a simple inflow minus outflow table, no balance sheet or opening balance.
- Month parsing is full names only, and the year is fixed to 2026.
- SQL validator is conservative (may reject harmless queries containing `;` in strings).
- Charts are bar charts only. Data is tiny and synthetic.
- Retry is tested with simulated failures, since SQLite read locks are hard to trigger naturally.

