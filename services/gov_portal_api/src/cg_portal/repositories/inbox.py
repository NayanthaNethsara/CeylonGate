from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.models import PolicyChange, Suggestion, TaskDone


class InboxRepository:
    """Async SQLAlchemy ORM repository for task inbox items, suggestions, and policy notices."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_suggestions(self, *, status: str | None = None) -> list[Suggestion]:
        query = select(Suggestion).order_by(Suggestion.created_at)
        if status is not None:
            query = query.where(Suggestion.status == status)
        return list(await self.session.scalars(query))

    async def get_suggestion(self, suggestion_id: str) -> Suggestion | None:
        return await self.session.get(Suggestion, suggestion_id)

    async def list_done_task_ids(self) -> set[str]:
        return set(await self.session.scalars(select(TaskDone.id)))

    def add_task_done(self, task_done: TaskDone) -> None:
        self.session.add(task_done)

    async def list_pending_policy_changes(
        self, *, exclude_proposer_id: str | None = None
    ) -> list[PolicyChange]:
        query = select(PolicyChange).where(PolicyChange.status == "pending")
        if exclude_proposer_id is not None:
            query = query.where(PolicyChange.proposed_by != exclude_proposer_id)
        return list(await self.session.scalars(query))

    async def list_sent_back_policy_changes(self, proposer_id: str) -> list[PolicyChange]:
        return list(
            await self.session.scalars(
                select(PolicyChange).where(
                    PolicyChange.proposed_by == proposer_id,
                    PolicyChange.status == "sent_back",
                )
            )
        )

    async def commit(self) -> None:
        await self.session.commit()
