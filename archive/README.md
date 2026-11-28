# Archive

Code replaced by the implementation guide's target structure, kept for reference (section 0.2).

| Archived | Replaced by |
|---|---|
| `services/gov-mcp-gateway` | `services/gateway` (pipeline, MCP, consent, audit) and `services/sandboxes` (ministry data) |
| `services/agents-gov` | `services/sovereign_agent` (immigration A2A) and `services/gov_portal_api` (Command Box, citizen assistant) |
| `services/agent-b2b`, `packages/core` | `services/hotel_agent` (`cg_hotel`, partner agent) and `packages/cg_common` |
| `docs/agents-a2a.md`, `architecture.md`, `auth.md`, `deployment.md`, `gov-mcp-gateway.md` | `docs/CeylonGate_Concept.md`, `docs/CeylonGate_Implementation_Guide.md`, `docs/decisions.md`, `docs/web-apps.md` |
| `tests/test_gateway.py`, `tests/test_auth.py`, `tests/test_agents.py` | `tests/gateway`, `tests/sovereign`, `tests/portal`, `tests/hotel`, `tests/scenario` |

Nothing here is installed or run. The replacements pass `scripts/run_scenario.py`.
