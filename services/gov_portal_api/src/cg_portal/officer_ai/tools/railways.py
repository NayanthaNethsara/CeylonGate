"""Read-only lookups for a railway supervisor. They return counts, never who booked."""

from typing import Any

from cg_portal.clients import gateway
from cg_portal.officer_ai.context import OfficerContext
from cg_portal.officer_ai.tools.common import ToolInputError, date_range, tool_error

# Rows one run lookup returns at most, so a wide question stays within the model's context.
MAX_RUN_ROWS = 80


def build_railways_tools(ctx: OfficerContext) -> list[Any]:
    def known_train(train_no: str) -> str:
        number = train_no.strip()
        if number not in ctx.targets:
            raise ToolInputError(f"{train_no} is not a train in the catalogue.")
        return number

    async def train_runs(date_from: str, date_to: str = "", train_no: str = "") -> dict[str, Any]:
        """Runs per day and class: seats, partner and citizen bookings, load, status and delay.
        Dates are YYYY-MM-DD, at most 14 days. Leave train_no empty for every train."""
        try:
            start, end = date_range(date_from, date_to, today=ctx.today)
            params = {"date_from": start.isoformat(), "date_to": end.isoformat()}
            if train_no.strip():
                params["train_no"] = known_train(train_no)
            runs = await gateway("GET", "/internal/railways/runs", params=params)
        except Exception as error:
            ctx.step("railways.train_runs", status="error")
            return tool_error(error)
        rows = [
            {
                "train": f"{run['train_no']} {run['name']}",
                "date": str(run["date"]),
                "class": run["travel_class"],
                "capacity": run["capacity"],
                "booked_partner": run["booked_partner"],
                "booked_citizen": run["booked_citizen"],
                "load_factor": run["load_factor"],
                "status": run["status"],
                "delay_minutes": run["delay_minutes"],
            }
            for run in runs
        ]
        detail = f"{train_no.strip() or 'All trains'} · {start}" + (
            f" to {end}" if end != start else ""
        )
        ctx.step("railways.train_runs", detail)
        return {"runs": rows[:MAX_RUN_ROWS], "more": max(0, len(rows) - MAX_RUN_ROWS)}

    async def cancellation_effect(
        train_no: str, date_from: str, date_to: str = ""
    ) -> dict[str, Any]:
        """How many bookings cancelling one train would hit, partner and citizen. Use it before
        drafting or when the officer asks who a cancellation affects."""
        try:
            number = known_train(train_no)
            start, end = date_range(date_from, date_to, today=ctx.today)
            effect = await gateway(
                "GET",
                "/internal/state-changes/effect",
                params={
                    "service": "railways",
                    "target": number,
                    "date_from": start.isoformat(),
                    "date_to": end.isoformat(),
                },
            )
        except Exception as error:
            ctx.step("railways.cancellation_effect", status="error")
            return tool_error(error)
        ctx.step("railways.cancellation_effect", f"Train {number} · {start} to {end}")
        return {"train": number, "from": str(start), "to": str(end), **effect}

    async def network_summary() -> dict[str, Any]:
        """Today's network totals: runs, bookings, load and disruptions."""
        try:
            summary = await gateway("GET", "/internal/railways/summary")
        except Exception as error:
            ctx.step("railways.network_summary", status="error")
            return tool_error(error)
        ctx.step("railways.network_summary")
        return summary

    return [train_runs, cancellation_effect, network_summary]
