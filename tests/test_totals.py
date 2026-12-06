from pathlib import Path


def test_total_revenue(analyst):
    assert analyst.ask("What is total revenue?").total == 106500


def test_total_expenses(analyst):
    assert analyst.ask("Show me total expenses").total == 76500


def test_total_profit(analyst):
    assert analyst.ask("What is our net profit?").total == 30000


def test_total_cash_flow(analyst):
    assert analyst.ask("What is the net cash flow?").total == 29000


def test_profit_equals_revenue_minus_expenses(analyst):
    rev = analyst.ask("revenue").total
    exp = analyst.ask("expenses").total
    assert analyst.ask("profit").total == rev - exp

def test_revenue_by_segment(analyst):
    ans = analyst.ask("revenue by segment")
    assert dict(ans.rows) == {"subscriptions": 75000, "services": 31500}
    assert ans.total == 106500
    assert ans.source == "router"   # no LLM involved


def test_expenses_by_category(analyst):
    ans = analyst.ask("expenses by category")
    assert dict(ans.rows) == {"payroll": 48000, "marketing": 19500, "infrastructure": 9000}
    assert ans.total == 76500


def test_breakdown_in_single_month(analyst):
    assert dict(analyst.ask("revenue by segment in March").rows) == {"subscriptions": 12000, "services": 5000}
    assert dict(analyst.ask("expenses by category in March").rows) == {
        "payroll": 8000, "marketing": 3000, "infrastructure": 1500}


def test_breakdown_totals_match_headline_totals(analyst):
    assert analyst.ask("revenue by segment").total == analyst.ask("total revenue").total
    assert analyst.ask("expenses by category").total == analyst.ask("total expenses").total
    
def test_single_month_filters(analyst):
    assert analyst.ask("revenue in March").total == 17000
    assert analyst.ask("profit in February").total == 3500
    assert analyst.ask("cash flow in February").total == 3000  # differs from profit: collections lag


def test_month_with_no_data(analyst):
    ans = analyst.ask("revenue in December")
    assert ans.total == 0 and "No data" in ans.text


def test_chart_is_created(analyst, tmp_path):
    ans = analyst.ask("plot revenue trend", out_dir=tmp_path)
    assert ans.chart_path and Path(ans.chart_path).exists()