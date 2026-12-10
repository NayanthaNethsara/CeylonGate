import ast
import os
import re
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlsplit

import asyncpg
from cg_common.cache import RedisCache
from cg_common.db import Database
from sqlalchemy import text

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://ceylongate:ceylongate_dev@localhost:5432/ceylongate_test",
)
TEST_CACHE_URL = os.getenv("TEST_CACHE_URL", "redis://localhost:6379/1")
TEST_TODAY = date(2026, 11, 26)


async def ensure_test_database() -> None:
    """Create the dedicated PostgreSQL test database if it does not yet exist."""
    parsed = urlsplit(TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://", 1))
    database_name = parsed.path.lstrip("/") or "ceylongate_test"
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", database_name):
        raise ValueError(f"Unsafe test database name: {database_name}")
    conn = await asyncpg.connect(
        user=parsed.username or "ceylongate",
        password=parsed.password or "ceylongate_dev",
        host=parsed.hostname or "localhost",
        port=parsed.port or 5432,
        database="postgres",
    )
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", database_name)
        if not exists:
            await conn.execute(f'CREATE DATABASE "{database_name}"')
    finally:
        await conn.close()


async def reset_schemas(database: Database, schemas: tuple[str, ...]) -> None:
    """Drop and recreate test schemas in PostgreSQL for isolated test runs."""
    async with database.engine.begin() as connection:
        for schema in schemas:
            await connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))


async def flush_test_redis() -> RedisCache:
    """Connect to the dedicated test Redis DB, verify connectivity, and flush keys."""
    cache = RedisCache(TEST_CACHE_URL)
    await cache.ping()
    await cache._redis.flushdb()
    return cache


_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_TRAIN_NAMES = {
    "podi menike": "1005",
    "udarata menike": "1015",
    "ella odyssey": "1045",
    "denuwara menike": "1047",
    "intercity express": "1001",
}


def _parse_test_command(prompt: str, schema: type[Any]) -> Any:
    text_match = re.search(r"Text:\s*(.+)$", prompt, re.DOTALL)
    raw = (text_match.group(1) if text_match else prompt).strip()
    today_match = re.search(r"Today is (\d{4}-\d{2}-\d{2})", prompt)
    today = date.fromisoformat(today_match.group(1)) if today_match else TEST_TODAY
    changes: list[dict[str, Any]] = []
    for clause in re.split(r"[;.]| and ", raw.lower()):
        days_match = re.search(r"(\d+|one|two|three|four|five)\s+days?", clause)
        raw_days = days_match.group(1) if days_match else None
        days = (int(raw_days) if raw_days.isdigit() else _NUMBER_WORDS[raw_days]) if raw_days else 1
        reason_match = re.search(r"(?:due to|because of)\s+([a-z ]+)", clause)
        reason = reason_match.group(1).strip().capitalize() if reason_match else None
        train_match = re.search(r"\btrain\s*(?:no\.?\s*)?(\d{4})\b", clause)
        train_target = (
            train_match.group(1)
            if train_match
            else next((num for name, num in _TRAIN_NAMES.items() if name in clause), None)
        )
        if train_target:
            end = today + timedelta(days=days - 1)
            tclass = "first" if "first" in clause or "1st" in clause else "second"
            if re.search(r"\b(cancel|cancelled|suspend)\b", clause):
                changes.append(
                    {
                        "service": "railways",
                        "action": "cancel_run",
                        "target": train_target,
                        "from_date": today,
                        "to_date": end,
                        "reason": reason,
                        "interpretation": f"Train {train_target} cancelled.",
                    }
                )
            elif re.search(r"\b(delay|delayed)\b", clause):
                mins_match = re.search(r"(\d+)\s*min", clause)
                mins = int(mins_match.group(1)) if mins_match else 30
                changes.append(
                    {
                        "service": "railways",
                        "action": "delay_run",
                        "target": train_target,
                        "from_date": today,
                        "to_date": end,
                        "delay_minutes": mins,
                        "reason": reason,
                        "interpretation": f"Train {train_target} delayed {mins}m.",
                    }
                )
            elif re.search(r"\b(fare|price)\b", clause):
                amt = re.search(r"(\d{3,5})", clause)
                changes.append(
                    {
                        "service": "railways",
                        "action": "update_fare",
                        "target": train_target,
                        "travel_class": tclass,
                        "fare_lkr": int(amt.group(1)) if amt else 1500,
                        "interpretation": f"Updated {tclass} fare for {train_target}.",
                    }
                )
            elif re.search(r"\b(restore|resume|running again|runs again)\b", clause):
                changes.append(
                    {
                        "service": "railways",
                        "action": "restore_run",
                        "target": train_target,
                        "from_date": today,
                        "to_date": end,
                        "interpretation": f"Train {train_target} restored.",
                    }
                )
            continue
        block_match = re.search(r"block\s*(\d)", clause)
        if not block_match or not 1 <= int(block_match.group(1)) <= 5:
            continue
        target = f"yala-b{block_match.group(1)}"
        if re.search(r"\b(close|closed|shut)\b", clause):
            end = today + timedelta(days=days - 1)
            changes.append(
                {
                    "service": "wildlife",
                    "action": "close_block",
                    "target": target,
                    "from_date": today,
                    "to_date": end,
                    "reason": reason,
                    "interpretation": f"Block {block_match.group(1)} closed.",
                }
            )
        elif re.search(r"\b(keep|stays?|remain)\b.*\bopen\b", clause):
            changes.append(
                {
                    "service": "wildlife",
                    "action": "no_change",
                    "target": target,
                    "interpretation": f"Block {block_match.group(1)} stays open.",
                }
            )
        elif re.search(r"\b(open|reopen)\b", clause):
            changes.append(
                {
                    "service": "wildlife",
                    "action": "open_block",
                    "target": target,
                    "interpretation": f"Block {block_match.group(1)} opened.",
                }
            )
    return schema.model_validate({"changes": changes})


async def test_officer_turn(turn: Any) -> Any:
    """Stands in for the officer agent graph: drafts what the rule parser reads in the text,
    on top of nothing (each message restates the whole draft, as the tests write them)."""
    from cg_portal.services.field_changes import OfficerTurn, ParsedChanges

    parsed = _parse_test_command(f"Today is {turn.today}\nText: {turn.text}", ParsedChanges)
    steps = [
        {"tool": "draft.set_change", "status": "ok", "detail": change.target}
        for change in parsed.changes
    ]
    return OfficerTurn(reply="", changes=parsed.changes or None, steps=steps)


async def test_generate_structured(_role: str, _system: str, prompt: str, schema: type[Any]) -> Any:
    """Deterministic offline model double used by automated integration tests."""
    name = schema.__name__
    if name == "ParsedChanges":
        return _parse_test_command(prompt, schema)
    if name == "ApplicationSummary":
        scopes_match = re.search(r"Requested scopes:\s*(\[[^\]]*\])", prompt)
        scopes = ast.literal_eval(scopes_match.group(1)) if scopes_match else ["railways:read"]
        company_match = re.search(r"Company:\s*(.+)", prompt)
        company = company_match.group(1).strip() if company_match else "Partner"
        return schema.model_validate(
            {
                "summary": f"{company} partner onboarding review.",
                "suggested_scopes": scopes,
                "suggested_rate_limit": 60,
                "risk_notes": ["Verify operator registration before approval."],
            }
        )
    if name == "SuggestionText":
        return schema.model_validate({"text": "Add one spare carriage for high passenger load."})
    if name == "CaseBrief":
        if "R4_WATCHLIST" in prompt or "R3_PRIOR_OVERSTAY" in prompt:
            recommendation = "reject"
        elif "R6_STAY_LENGTH" in prompt:
            recommendation = "request_info"
        else:
            recommendation = "approve"
        return schema.model_validate(
            {
                "summary": "Prepared sovereign ETA review brief.",
                "flags": [],
                "evidence_checked": ["Passport record", "Visit history", "Watchlist"],
                "recommendation": recommendation,
                "reasoning": "Evaluated against immigration policy rules.",
                "suggested_question": (
                    "Will the traveller apply for an extension before day 30?"
                    if recommendation == "request_info"
                    else None
                ),
                "confidence": "high",
            }
        )
    if name == "GroupPermitBrief":
        closed = "'block_status': 'closed'" in prompt or '"block_status": "closed"' in prompt
        return schema.model_validate(
            {
                "summary": "Evaluated wildlife group permit request.",
                "recommendation": "reject" if closed else "approve",
                "suggested_start_time": "06:00",
                "reasoning": "Park block is closed." if closed else "Capacity available.",
                "confidence": "high",
            }
        )
    raise ValueError(f"Unhandled schema in test_generate_structured: {name}")
