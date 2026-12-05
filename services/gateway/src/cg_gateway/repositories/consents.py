from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.models import Consent, ConsentRequest


class ConsentRepository:
    """Async SQLAlchemy ORM repository for consent requests and granted consents."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_request(self, request_id: str) -> ConsentRequest | None:
        return await self.session.get(ConsentRequest, request_id)

    def add_request(self, request: ConsentRequest) -> None:
        self.session.add(request)

    async def get_consent_by_request_id(self, request_id: str) -> Consent | None:
        return await self.session.scalar(select(Consent).where(Consent.request_id == request_id))

    def add_consent(self, consent: Consent) -> None:
        self.session.add(consent)

    async def commit(self) -> None:
        await self.session.commit()
