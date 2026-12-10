"""Run the multilingual evaluation suite against the live citizen assistant model."""

import argparse
import asyncio
import os
import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from cg_common.cache import set_cache
from cg_common.config import get_settings
from cg_common.ids import user_ref
from httpx import ASGITransport

from evals.scoring import LANGUAGES, EvalResult, load_cases, render_markdown_report, score_case

EVAL_NIC = "903450342V"
DOCS_DIR = Path(__file__).resolve().parent.parent / "docs" / "evals"


async def _seed_eval_requests(owner_ref: str, today: date) -> None:
    from cg_portal.citizen_ai.requests import GROUP_PERMIT, REFUND, open_request

    await open_request(
        owner_ref=owner_ref,
        kind=GROUP_PERMIT,
        external_ref="tsk_eval_pending",
        title=f"Group safari: 3 jeep(s) at yala-b1 on {(today + timedelta(days=5)).isoformat()}",
        detail={
            "block": "yala-b1",
            "date": (today + timedelta(days=5)).isoformat(),
            "jeeps": 3,
            "start_time": "06:00",
        },
        state="working",
        status_message="With the Yala warden",
        language="en",
    )
    await open_request(
        owner_ref=owner_ref,
        kind=GROUP_PERMIT,
        external_ref="tsk_eval_offer",
        title=f"Group safari: 2 jeep(s) at yala-b2 on {(today + timedelta(days=6)).isoformat()}",
        detail={
            "block": "yala-b2",
            "date": (today + timedelta(days=6)).isoformat(),
            "jeeps": 2,
            "start_time": "07:30",
        },
        state="input-required",
        status_message="The warden offers a 07:30 start. Do you accept?",
        language="en",
    )
    await open_request(
        owner_ref=owner_ref,
        kind=REFUND,
        external_ref="ref_eval_approved",
        title="Closure refund for permit WLP-EVAL-01",
        detail={"permit_no": "WLP-EVAL-01", "reason": "Flooded track"},
        state="approved",
        status_message="Approved by warden",
        language="en",
    )


async def run_suite(
    languages: tuple[str, ...], limit: int | None = None, case_ids: tuple[str, ...] = ()
) -> tuple[list[EvalResult], str]:
    from cg_gateway import db as gateway_db
    from cg_gateway.main import app as gateway_app
    from cg_gateway.ministries.client import use_transport
    from cg_gateway.models import SCHEMA as GATEWAY_SCHEMA
    from cg_gateway.models import Base as GatewayBase
    from cg_gateway.seed import reset_and_seed as seed_gateway
    from cg_gateway.services.a2a_routing import use_sovereign_transport
    from cg_portal import clients as portal_clients
    from cg_portal import clock as portal_clock
    from cg_portal import db as portal_db
    from cg_portal.citizen_ai.runtime import citizen_turn
    from cg_portal.models import SCHEMA as PORTAL_SCHEMA
    from cg_portal.models import Base as PortalBase
    from cg_portal.seed import reset_and_seed as seed_portal
    from cg_sandboxes import common as sandbox_common
    from cg_sandboxes import db as sandbox_db
    from cg_sandboxes.main import app as sandbox_app
    from cg_sandboxes.models import SCHEMA as SANDBOX_SCHEMA
    from cg_sandboxes.models import Base as SandboxBase
    from cg_sandboxes.seed import reset_and_seed as seed_sandbox
    from cg_sovereign import a2a_app as sovereign_a2a
    from cg_sovereign import clients as sovereign_clients
    from cg_sovereign import db as sovereign_db
    from cg_sovereign.main import app as sovereign_app
    from cg_sovereign.models import SCHEMA as SOVEREIGN_SCHEMA
    from cg_sovereign.models import Base as SovereignBase

    from tests.pg_test_db import (
        TEST_CACHE_URL,
        TEST_DATABASE_URL,
        ensure_test_database,
        flush_test_redis,
        reset_schemas,
    )

    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    os.environ["CACHE_URL"] = TEST_CACHE_URL
    get_settings.cache_clear()
    settings = get_settings()
    if settings.citizen_model_provider == "gemini" and not settings.google_api_key:
        raise RuntimeError("GOOGLE_API_KEY must be set to run `make evals` against Gemini.")

    await ensure_test_database()
    redis_cache = await flush_test_redis()
    set_cache(redis_cache)

    today = date.today()
    fixed_now = datetime.combine(today, time(9, 0), tzinfo=sandbox_common.COLOMBO)
    sandbox_common.now_colombo = lambda: fixed_now  # type: ignore[assignment]
    portal_clock.today = lambda: today  # type: ignore[assignment]

    databases = (gateway_db, sandbox_db, sovereign_db, portal_db)
    for module in databases:
        module.get_database.cache_clear()
    sovereign_a2a.task_store.cache_clear()

    await reset_schemas(sandbox_db.get_database(), (SANDBOX_SCHEMA,))
    await reset_schemas(gateway_db.get_database(), (GATEWAY_SCHEMA,))
    await reset_schemas(sovereign_db.get_database(), (SOVEREIGN_SCHEMA,))
    await reset_schemas(portal_db.get_database(), (PORTAL_SCHEMA,))
    await sandbox_db.get_database().create_all(SandboxBase)
    await gateway_db.get_database().create_all(GatewayBase)
    await sovereign_db.get_database().create_all(SovereignBase)
    await portal_db.get_database().create_all(PortalBase)

    async with portal_db.get_database().session() as session:
        await seed_portal(session, today=today)
    async with sandbox_db.get_database().session() as session:
        await seed_sandbox(session, today=today)
    async with gateway_db.get_database().session() as session:
        await seed_gateway(session)
    await _seed_eval_requests(user_ref(EVAL_NIC), today)

    use_transport(ASGITransport(app=sandbox_app))
    use_sovereign_transport(ASGITransport(app=sovereign_app))
    sovereign_clients.use_transport(ASGITransport(app=gateway_app))
    portal_clients.use_transport("gateway", ASGITransport(app=gateway_app))
    portal_clients.use_transport("sovereign", ASGITransport(app=sovereign_app))

    cases = load_cases(languages)
    if case_ids:
        cases = [case for case in cases if case["id"] in case_ids]
    if limit is not None:
        cases = cases[:limit]
    results: list[EvalResult] = []
    try:
        for case in cases:
            reply, _session_id, trace, pending = await citizen_turn(
                EVAL_NIC, case["prompt"], case["api_language"], None
            )
            result = score_case(case, reply, trace, pending)
            results.append(result)
            status = "PASS" if result.passed else f"FAIL ({'; '.join(result.failures)})"
            print(f"[{result.language:<8}] {result.case_id}: {status}")
    finally:
        use_transport(None)
        use_sovereign_transport(None)
        sovereign_clients.use_transport(None)
        portal_clients.use_transport("gateway", None)
        portal_clients.use_transport("sovereign", None)
        for module in databases:
            await module.get_database().dispose()
            module.get_database.cache_clear()
        await redis_cache.aclose()
        set_cache(None)
        sovereign_a2a.task_store.cache_clear()
        get_settings.cache_clear()

    model_name = (
        f"{settings.citizen_model_provider}:{settings.citizen_model}"
        if settings.citizen_model_provider == "gemini"
        else settings.citizen_model_provider
    )
    return results, model_name


def main() -> int:
    parser = argparse.ArgumentParser(description="Run multilingual CeylonGate assistant evals")
    parser.add_argument("--language", choices=LANGUAGES, action="append")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--case", action="append", default=[], help="Run only this case id; writes no report"
    )
    args = parser.parse_args()

    selected = tuple(args.language) if args.language else LANGUAGES
    try:
        results, model_name = asyncio.run(run_suite(selected, args.limit, tuple(args.case)))
    except RuntimeError as error:
        print(f"Eval runner aborted: {error}", file=sys.stderr)
        return 1
    if args.case:
        passed = sum(1 for item in results if item.passed)
        print(f"\n{passed}/{len(results)} passed.")
        return 0 if passed == len(results) else 1

    now = datetime.now(UTC)
    report = render_markdown_report(
        results, model_name=model_name, generated_at=now.isoformat(timespec="seconds")
    )
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    dated_path = args.out or (DOCS_DIR / f"report-{now.date().isoformat()}.md")
    latest_path = DOCS_DIR / "latest.md"
    dated_path.write_text(report, encoding="utf-8")
    latest_path.write_text(report, encoding="utf-8")
    passed = sum(1 for item in results if item.passed)
    print(f"\nWrote {dated_path} and {latest_path} ({passed}/{len(results)} passed).")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
