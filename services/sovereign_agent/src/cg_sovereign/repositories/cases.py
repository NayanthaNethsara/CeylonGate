from datetime import datetime
from typing import Any

from cg_common.errors import CGError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sovereign.models import Case, CaseEvent, RuleValue


class CaseRepository:
    """Async SQLAlchemy ORM repository for sovereign cases, timelines, and rules."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_case(self, case_id: str) -> Case:
        case = await self.session.get(Case, case_id)
        if case is None:
            raise CGError("NOT_FOUND", "Case not found")
        return case

    async def list_cases(
        self, *, state: str | None = None, skill: str | None = None, limit: int = 50
    ) -> list[Case]:
        query = select(Case).order_by(Case.sla_due_at.is_(None), Case.sla_due_at, Case.created_at)
        if state:
            query = query.where(Case.state == state)
        if skill:
            query = query.where(Case.skill == skill)
        return list(await self.session.scalars(query.limit(min(limit, 200))))

    async def list_events(self, case_id: str) -> list[CaseEvent]:
        return list(
            await self.session.scalars(
                select(CaseEvent).where(CaseEvent.case_id == case_id).order_by(CaseEvent.id)
            )
        )

    async def count_decided(self) -> int:
        return int(
            await self.session.scalar(
                select(func.count()).select_from(Case).where(Case.decided_by.is_not(None))
            )
            or 0
        )

    async def count_overrides(self) -> int:
        return int(
            await self.session.scalar(
                select(func.count()).select_from(Case).where(Case.override.is_(True))
            )
            or 0
        )

    async def list_cases_since(self, since: datetime) -> list[Case]:
        return list(await self.session.scalars(select(Case).where(Case.created_at >= since)))

    async def get_rule_value(self, key: str, *, lock: bool = False) -> RuleValue | None:
        return await self.session.get(RuleValue, key, with_for_update=lock)

    async def set_rule_value(self, key: str, value: dict[str, Any]) -> None:
        row = await self.get_rule_value(key)
        if row is None:
            self.session.add(RuleValue(key=key, value=value))
        else:
            row.value = value

    def add_rule_value(self, rule_value: RuleValue) -> None:
        self.session.add(rule_value)

    async def commit(self) -> None:
        await self.session.commit()
