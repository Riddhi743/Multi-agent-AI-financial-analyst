import logging
import re
import sqlite3
import time
from pathlib import Path

log = logging.getLogger("analyst.safety")

MAX_ATTEMPTS = 3  # hard cap on total tries


# ---------- Layer 1: validate SQL text before it runs ----------
class UnsafeSQLError(ValueError):
    pass


FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|truncate|"
    r"attach|detach|pragma|vacuum|reindex)\b",
    re.IGNORECASE,
)


def validate_sql(sql: str) -> str:
    s = (sql or "").strip().rstrip(";").strip()
    if not s:
        raise UnsafeSQLError("Empty query.")
    if ";" in s:
        raise UnsafeSQLError("Multiple statements are not allowed.")
    if "--" in s or "/*" in s:
        raise UnsafeSQLError("SQL comments are not allowed.")
    if not re.match(r"^(select|with)\b", s, re.IGNORECASE):
        raise UnsafeSQLError("Only SELECT queries are allowed.")
    m = FORBIDDEN.search(s)
    if m:
        raise UnsafeSQLError(f"Forbidden keyword: {m.group(1).upper()}")
    return s


# ---------- Layer 2: the DB connection itself is read-only ----------
# sqlite action codes: 21=SELECT, 20=READ, 31=FUNCTION, 33=RECURSIVE
_ALLOWED_ACTIONS = {21, 20, 31, 33}


def _authorizer(action, arg1, arg2, dbname, source):
    return sqlite3.SQLITE_OK if action in _ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


def connect_readonly(path) -> sqlite3.Connection:
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.set_authorizer(_authorizer)
    return conn


# ---------- Layer 3: bounded retries for transient failures only ----------
class TransientError(Exception):
    """Temporary failure (rate limit, 5xx, network) that is safe to retry."""


def is_transient(exc: Exception) -> bool:
    if isinstance(exc, TransientError):
        return True
    return isinstance(exc, sqlite3.OperationalError) and any(
        k in str(exc).lower() for k in ("locked", "busy")
    )


def with_retries(fn, *args, max_attempts=MAX_ATTEMPTS, base_delay=0.1, sleep=time.sleep, **kwargs):
    max_attempts = min(max_attempts, MAX_ATTEMPTS)
    attempt = 0
    while True:
        attempt += 1
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            if not is_transient(exc) or attempt >= max_attempts:
                raise
            log.warning("Transient error (%s). Retry %d/%d", exc, attempt, max_attempts - 1)
            sleep(base_delay * 2 ** (attempt - 1))