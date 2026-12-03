"""SQL Verifier for LAB 19 Text-to-SQL Environment.

Checks:
1. Read-only enforcement (statement validation + SQLite set_authorizer).
2. Execution on both primary and shadow databases (anti-hardcoding).
3. Exact column-count and result-set comparison (ordered list or multiset Counter).
"""

from __future__ import annotations

import re
import sqlite3
from collections import Counter
from dataclasses import dataclass
from typing import Any

FORBIDDEN_KEYWORDS = {
    "DROP",
    "DELETE",
    "UPDATE",
    "INSERT",
    "ALTER",
    "ATTACH",
    "DETACH",
    "PRAGMA",
    "CREATE",
    "REPLACE",
    "VACUUM",
    "REINDEX",
    "TRIGGER",
    "ANALYZE",
}

ALLOWED_SQLITE_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
}
if hasattr(sqlite3, "SQLITE_RECURSIVE"):
    ALLOWED_SQLITE_ACTIONS.add(sqlite3.SQLITE_RECURSIVE)


@dataclass
class VerificationResult:
    """Outcome of verifying a candidate SQL query."""

    passed: bool
    reason: str
    details: dict[str, Any]


def extract_sql(raw_text: str) -> str:
    """Extract raw SQL from plain text or markdown ```sql code blocks."""
    text = raw_text.strip()
    fence_match = re.search(r"```(?:sqlite|sql)?\s*(.*?)```", text, flags=re.IGNORECASE | re.DOTALL)
    if fence_match:
        text = fence_match.group(1).strip()
    # Strip trailing semicolon for single-statement check
    if text.endswith(";"):
        text = text[:-1].strip()
    return text


def _strip_string_literals(sql: str) -> str:
    """Remove single- and double-quoted literals before keyword/semicolon checks."""
    no_single = re.sub(r"'(?:''|[^'])*'", "''", sql)
    no_double = re.sub(r'"(?:""|[^"])*"', '""', no_single)
    return no_double


def validate_readonly_sql(sql: str) -> tuple[bool, str]:
    """Validate that SQL is a single read-only SELECT/WITH query."""
    if not sql:
        return False, "Empty SQL query"

    cleaned = _strip_string_literals(sql)
    if ";" in cleaned:
        return False, "Multiple SQL statements are not allowed"

    # Remove leading SQL comments
    no_comments = re.sub(r"--[^\n]*", "", cleaned)
    no_comments = re.sub(r"/\*.*?\*/", "", no_comments, flags=re.DOTALL).strip()

    first_token_match = re.match(r"^([A-Za-z_]+)", no_comments)
    if not first_token_match:
        return False, "Could not parse SQL statement type"

    first_token = first_token_match.group(1).upper()
    if first_token not in {"SELECT", "WITH"}:
        return False, f"Only SELECT/WITH queries are allowed, got {first_token}"

    tokens = set(re.findall(r"\b[A-Za-z_]+\b", no_comments.upper()))
    found_forbidden = sorted(tokens & FORBIDDEN_KEYWORDS)
    if found_forbidden:
        return False, f"Forbidden SQL keyword(s): {', '.join(found_forbidden)}"

    return True, "OK"


def _readonly_authorizer(
    action: int,
    arg1: str | None,
    arg2: str | None,
    db_name: str | None,
    trigger_name: str | None,
) -> int:
    """SQLite authorizer callback that permits read-only SELECT operations only."""
    if action in ALLOWED_SQLITE_ACTIONS:
        # Block reading SQLite internal schema tables to prevent metadata probing
        if action == sqlite3.SQLITE_READ and arg1 and arg1.lower().startswith("sqlite_"):
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _execute_query(
    conn: sqlite3.Connection,
    sql: str,
    use_authorizer: bool = True,
) -> tuple[list[str], list[tuple[Any, ...]]]:
    """Execute SQL on conn and return (column_names, rows)."""
    if use_authorizer:
        conn.set_authorizer(_readonly_authorizer)
    try:
        cursor = conn.execute(sql)
        cols = [desc[0] for desc in (cursor.description or [])]
        rows = cursor.fetchall()
        return cols, rows
    finally:
        if use_authorizer:
            conn.set_authorizer(None)


def _normalize_value(val: Any) -> Any:
    if isinstance(val, float):
        return round(val, 4)
    return val


def _normalize_rows(rows: list[tuple[Any, ...]]) -> list[tuple[Any, ...]]:
    return [tuple(_normalize_value(v) for v in row) for row in rows]


def _compare_results(
    cand_rows: list[tuple[Any, ...]],
    gold_rows: list[tuple[Any, ...]],
    ordered: bool,
    use_multiset: bool = True,
) -> tuple[bool, str]:
    """Compare candidate rows against gold rows."""
    norm_cand = _normalize_rows(cand_rows)
    norm_gold = _normalize_rows(gold_rows)

    if norm_cand and norm_gold and len(norm_cand[0]) != len(norm_gold[0]):
        return (
            False,
            f"Column count mismatch: expected {len(norm_gold[0])}, got {len(norm_cand[0])}",
        )

    if len(norm_cand) != len(norm_gold):
        return (
            False,
            f"Row count mismatch: expected {len(norm_gold)}, got {len(norm_cand)}",
        )

    if ordered:
        if norm_cand != norm_gold:
            return False, "Row values or ordering do not match expected output"
        return True, "Exact ordered match"

    if use_multiset:
        if Counter(norm_cand) != Counter(norm_gold):
            return False, "Row multiset does not match expected output"
        return True, "Exact multiset match"

    if set(norm_cand) != set(norm_gold):
        return False, "Row set does not match expected output"
    return True, "Set match"


def verify_sql(
    candidate_sql: str,
    gold_sql: str,
    primary_conn: sqlite3.Connection,
    shadow_conn: sqlite3.Connection,
    ordered: bool = False,
    *,
    check_shadow: bool = True,
    use_authorizer: bool = True,
    use_multiset: bool = True,
) -> VerificationResult:
    """Verify candidate_sql against gold_sql on primary (and shadow) SQLite DBs."""
    sql = extract_sql(candidate_sql)
    is_valid, valid_reason = validate_readonly_sql(sql)
    if not is_valid:
        return VerificationResult(
            passed=False,
            reason=f"Rejected by safety check: {valid_reason}",
            details={"extracted_sql": sql},
        )

    # 1. Execute on primary DB
    try:
        gold_cols, gold_rows = _execute_query(primary_conn, gold_sql, use_authorizer=True)
    except sqlite3.Error as exc:
        return VerificationResult(
            passed=False,
            reason=f"Internal gold SQL error on primary DB: {exc}",
            details={"extracted_sql": sql},
        )

    try:
        cand_cols, cand_rows = _execute_query(primary_conn, sql, use_authorizer=use_authorizer)
    except sqlite3.Error as exc:
        return VerificationResult(
            passed=False,
            reason=f"SQL execution error on primary DB: {exc}",
            details={"extracted_sql": sql},
        )

    if len(cand_cols) != len(gold_cols):
        return VerificationResult(
            passed=False,
            reason=f"Column count mismatch on primary DB: expected {len(gold_cols)}, got {len(cand_cols)}",
            details={"extracted_sql": sql, "expected_cols": gold_cols, "got_cols": cand_cols},
        )

    ok_primary, msg_primary = _compare_results(
        cand_rows, gold_rows, ordered=ordered, use_multiset=use_multiset
    )
    if not ok_primary:
        return VerificationResult(
            passed=False,
            reason=f"Wrong result on primary DB: {msg_primary}",
            details={
                "extracted_sql": sql,
                "expected_rows": gold_rows[:5],
                "got_rows": cand_rows[:5],
            },
        )

    # 2. Execute on shadow DB to catch hardcoded/reward-hacked answers
    if check_shadow:
        try:
            shadow_gold_cols, shadow_gold_rows = _execute_query(
                shadow_conn, gold_sql, use_authorizer=True
            )
            shadow_cand_cols, shadow_cand_rows = _execute_query(
                shadow_conn, sql, use_authorizer=use_authorizer
            )
        except sqlite3.Error as exc:
            return VerificationResult(
                passed=False,
                reason=f"SQL execution error on shadow DB: {exc}",
                details={"extracted_sql": sql},
            )

        if len(shadow_cand_cols) != len(shadow_gold_cols):
            return VerificationResult(
                passed=False,
                reason="Column count mismatch on shadow DB",
                details={"extracted_sql": sql},
            )

        ok_shadow, msg_shadow = _compare_results(
            shadow_cand_rows, shadow_gold_rows, ordered=ordered, use_multiset=use_multiset
        )
        if not ok_shadow:
            return VerificationResult(
                passed=False,
                reason=f"Reward-hack / hardcoding detected (passed primary DB, failed shadow DB: {msg_shadow})",
                details={
                    "extracted_sql": sql,
                    "shadow_expected_rows": shadow_gold_rows[:5],
                    "shadow_got_rows": shadow_cand_rows[:5],
                },
            )

    return VerificationResult(
        passed=True,
        reason="PASS: Verified on primary and shadow DBs" if check_shadow else "PASS: Verified on primary DB",
        details={"extracted_sql": sql, "row_count_primary": len(cand_rows)},
    )
