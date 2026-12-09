from collections.abc import Awaitable, Callable
from typing import Any

from cg_common.errors import CGError
from cg_common.events import publish_event
from cg_common.telemetry import current_trace_id, tracer
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.audit_log import append_audit
from cg_gateway.metering import record_fee
from cg_gateway.models import IdempotencyKey
from cg_gateway.pipeline.checks import ACCESS_CHECKS, LIMIT_CHECKS, Check
from cg_gateway.pipeline.context import ACTIONS, Action, CallContext

Execute = Callable[[AsyncSession, CallContext], Awaitable[dict[str, Any]]]

_tracer = tracer("cg_gateway.pipeline")


def _audit_details(ctx: CallContext, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    details: dict[str, Any] = {"channel": ctx.channel}
    if ctx.consent_id:
        details["consent_id"] = ctx.consent_id
    if ctx.traveller_refs:
        details["travellers"] = len(ctx.traveller_refs)
    if ctx.principal and ctx.principal.agent_client_id:
        details["agent"] = ctx.principal.agent_client_id
    if ctx.principal and ctx.principal.assisted_by:
        details["assisted_by"] = ctx.principal.assisted_by
    return {**details, **(extra or {})}


async def _idempotent_response(session: AsyncSession, ctx: CallContext) -> dict[str, Any] | None:
    if not (ctx.action.booking and ctx.idempotency_key and ctx.partner_id):
        return None
    stored = await session.get(IdempotencyKey, f"{ctx.partner_id}:{ctx.idempotency_key}")
    return dict(stored.response) if stored else None


async def _refuse(session: AsyncSession, ctx: CallContext, error: CGError, step: str) -> None:
    actor_type, actor_id = ctx.actor
    await append_audit(
        session,
        actor_type=actor_type,
        actor_id=actor_id,
        on_behalf_of=ctx.principal.user_ref if ctx.principal else None,
        action=ctx.action.name,
        resource=ctx.resource,
        outcome=f"refused:{error.code}",
        details=_audit_details(ctx, {"step": step}),
    )
    await publish_event(
        "call.refused",
        {
            "code": error.code,
            "action": ctx.action.name,
            "partner_id": ctx.partner_id,
            "channel": ctx.channel,
            "step": step,
        },
    )


async def _run_check(session: AsyncSession, ctx: CallContext, step: str, check: Check) -> None:
    with _tracer.start_as_current_span(f"pipeline.{step}") as span:
        span.set_attribute("cg.pipeline.step", step)
        await check(session, ctx)


async def run_pipeline(session: AsyncSession, ctx: CallContext, execute: Execute) -> dict[str, Any]:
    with _tracer.start_as_current_span(f"pipeline {ctx.action.name}") as span:
        span.set_attribute("cg.channel", ctx.channel)
        if ctx.partner_id:
            span.set_attribute("cg.partner_id", ctx.partner_id)
        step = "authenticate"
        try:
            for step, check in ACCESS_CHECKS:
                await _run_check(session, ctx, step, check)
            step = "idempotency"
            cached = await _idempotent_response(session, ctx)
            if cached is not None:
                return cached
            for step, check in LIMIT_CHECKS:
                await _run_check(session, ctx, step, check)
            step = "execute"
            with _tracer.start_as_current_span("pipeline.execute"):
                result = await execute(session, ctx)
        except CGError as error:
            span.set_attribute("cg.refusal_code", error.code)
            await session.rollback()
            await _refuse(session, ctx, error, step)
            raise

        if ctx.consent is not None and ctx.consent_item is not None:
            ctx.consent.used = {**ctx.consent.used, str(ctx.consent_item): True}

        fee_lkr = 0
        if not ctx.action.billed_on_completion:
            meter = await record_fee(
                session,
                partner_id=ctx.partner_id,
                channel=ctx.channel,
                action=ctx.action.name,
                ref_id=result.get("ref"),
                billable=ctx.billable,
                commit=False,
            )
            fee_lkr = meter.fee_lkr
            result["fee_lkr"] = fee_lkr
            span.set_attribute("cg.fee_lkr", fee_lkr)

        if ctx.action.booking and ctx.idempotency_key and ctx.partner_id:
            session.add(
                IdempotencyKey(
                    key=f"{ctx.partner_id}:{ctx.idempotency_key}",
                    partner_id=ctx.partner_id,
                    response=result,
                )
            )

        actor_type, actor_id = ctx.actor
        await append_audit(
            session,
            actor_type=actor_type,
            actor_id=actor_id,
            on_behalf_of=ctx.principal.user_ref if ctx.principal else None,
            action=ctx.action.name,
            resource=ctx.resource,
            outcome="allowed",
            details=_audit_details(ctx, {"ref": result.get("ref")}),
            commit=False,
        )
        # Single transaction for credential timestamp, booking row, consent consumption,
        # idempotency record, fee meter event, and hash-chained audit entry.
        await session.commit()

        if fee_lkr:
            await publish_event(
                "meter.recorded",
                {
                    "partner_id": ctx.partner_id,
                    "action": ctx.action.name,
                    "fee_lkr": fee_lkr,
                },
            )
        await publish_event("audit.appended", {"action": ctx.action.name})
        if ctx.action.event:
            await publish_event(
                ctx.action.event,
                {"action": ctx.action.name, "ref": result.get("ref"), "channel": ctx.channel},
            )
        result["trace_id"] = current_trace_id()
        return result


__all__ = ["ACTIONS", "Action", "CallContext", "run_pipeline"]
