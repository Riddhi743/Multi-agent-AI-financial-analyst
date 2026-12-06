import pytest
from analyst.audit import AuditLog
from analyst.orchestrator import FinancialAnalyst
from seed_db import build_db


@pytest.fixture()
def db_path(tmp_path):
    return build_db(tmp_path / "finance.db")


@pytest.fixture()
def analyst(db_path):
        return FinancialAnalyst(db_path, audit=AuditLog(path=None), use_llm=False)