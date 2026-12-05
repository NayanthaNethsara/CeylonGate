from functools import lru_cache

from a2a.server.context import ServerCallContext
from a2a.server.request_handlers import DefaultRequestHandlerV2
from a2a.server.routes.agent_card_routes import create_agent_card_routes
from a2a.server.routes.jsonrpc_routes import create_jsonrpc_routes
from a2a.server.tasks.database_task_store import DatabaseTaskStore
from a2a.server.tasks.task_store import TaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    HTTPAuthSecurityScheme,
    ListTasksRequest,
    ListTasksResponse,
    SecurityRequirement,
    SecurityScheme,
    Task,
)
from cg_common.config import get_settings
from starlette.routing import Route

from cg_sovereign.a2a_bridge import SovereignExecutor
from cg_sovereign.db import get_database

RPC_PATH = "/a2a"


def agent_card() -> AgentCard:
    gateway = get_settings().public_gateway_url.rstrip("/")
    return AgentCard(
        name="Sri Lanka Sovereign Government Agent",
        description="Handles sensitive government services. Returns outcomes only.",
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(
                url=f"{gateway}/a2a/sovereign", protocol_binding="JSONRPC", protocol_version="1.0"
            )
        ],
        capabilities=AgentCapabilities(streaming=False, push_notifications=True),
        security_schemes={
            "bearer": SecurityScheme(
                http_auth_security_scheme=HTTPAuthSecurityScheme(
                    scheme="bearer",
                    bearer_format="JWT",
                    description="WSO2 on-behalf-of token for the guest, plus X-CG-Consent",
                )
            )
        },
        security_requirements=[SecurityRequirement(schemes={"bearer": {}})],
        default_input_modes=["application/json"],
        default_output_modes=["application/json", "text/plain"],
        skills=[
            AgentSkill(
                id="eta_application",
                name="ETA application",
                description=(
                    "Apply for Electronic Travel Authorisation for travellers covered by the "
                    "guest's consent. Data part: travellers (consent traveller tokens), "
                    "arrival_date, departure_date, purpose, accommodation. Returns a signed "
                    "outcome per traveller. May ask for proof of accommodation."
                ),
                tags=["immigration", "eta"],
                input_modes=["application/json"],
                output_modes=["application/json"],
            ),
            AgentSkill(
                id="group_permit_request",
                name="Group safari permit request",
                description=(
                    "Ask for several jeeps on one national park block and day (for approved "
                    "partners or citizens). Data part: block, date, jeeps, preferred_start. "
                    "Always decided by the warden, who may counter-offer a start time."
                ),
                tags=["wildlife", "yala"],
                input_modes=["application/json"],
                output_modes=["application/json"],
            ),
        ],
    )


@lru_cache
def task_store() -> DatabaseTaskStore:
    return DatabaseTaskStore(
        get_database().engine,
        create_table=False,
        owner_resolver=lambda _context: "sovereign",
    )


class CurrentTaskStore(TaskStore):
    async def get(self, task_id: str, context: ServerCallContext) -> Task | None:
        return await task_store().get(task_id, context)

    async def save(self, task: Task, context: ServerCallContext) -> None:
        await task_store().save(task, context)

    async def delete(self, task_id: str, context: ServerCallContext) -> None:
        await task_store().delete(task_id, context)

    async def list(self, params: ListTasksRequest, context: ServerCallContext) -> ListTasksResponse:
        return await task_store().list(params, context)


def a2a_routes() -> list[Route]:
    handler = DefaultRequestHandlerV2(
        agent_executor=SovereignExecutor(), task_store=CurrentTaskStore(), agent_card=agent_card()
    )
    return [
        *create_jsonrpc_routes(handler, rpc_url=RPC_PATH),
        *create_agent_card_routes(agent_card()),
    ]
