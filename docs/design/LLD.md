# Stayline low-level design

[System design](SYSTEM_DESIGN.md) · [High-level design](HLD.md) · [MCP tool contracts](../TOOL_CONTRACTS.md)

## API and persistence

| Operation | Contract |
| --- | --- |
| Redeem invitation | Validates a single-use invitation and creates a secure, HTTP-only session. The response carries remaining investigations and a CSRF token for protected requests. |
| Create investigation | Accepts a question and stay date or an eligible, explicit follow-up. Checks ownership before loading prior context, reserves quota and initializes checkpointed state. |
| Stream investigation | Checks the current actor scope before emitting SSE stage, tool, evidence and result events. Recorded public replay uses a packaged evidence path. |
| Approve strategy | Checks ownership and the exact strategy hash, then resumes the interrupted graph. Decline ends the strategy path. Approval invokes the simulated write under an action-specific capability. |
| Roll back strategy | Requires explicit rollback approval and the expected strategy hash. The operations boundary records an auditable simulated transition. |

[FastAPI routes](../../hotel_studio/api.py) · [Store and transactional transitions](../../hotel_studio/investigation_store.py)

## Graph state and routing

The graph uses a typed investigation state with actor, stay, question and scoped prior context. Planning adds intent, selected specialists and allowed tools. Each specialist writes its own result field. The additive reducer merges the tool-call list when selected branches run in parallel. The graph sets a 16-call budget and reserves capacity for later strategy operations.

| Node or step | Behavior |
| --- | --- |
| Plan and dispatch | Validate intent and tool selection, then dynamically fan out to `analytics`, `model` and `policy`. Unsafe requests take the stopped path. |
| Assess | Join specialist outcomes. Return to dispatch at most once for eligible failed branches. Route read-only evidence to response handling, strategy evidence to optimization, or missing evidence to abstention. |
| Optimization and critic | Request a constrained simulation from the models server, validate via operations, check forecast provenance and persist the proposal. Reject invalid or insufficiently supported strategies. |
| Synthesis | Select from verified facts. The adapter checks the evidence selection and preserves server-rendered values and source references. Missing required evidence abstains. |
| Approval and resumption | Interrupt with the proposed strategy hash. Resume on a validated decision. Use action-specific authorization for simulated application or explicit rollback. |

[Graph implementation](../../hotel_studio/investigation.py) · [Vertex adapter](../../hotel_studio/vertex_advisor.py)

## MCP, model and retrieval boundaries

| Server | Registered responsibilities |
| --- | --- |
| Analytics | Reservations, inventory, channel metrics, market events and daily metrics. |
| Models | Cancellation prediction, SHAP, demand forecast and strategy optimization. Also exposes registered model references. |
| Knowledge | Policy search and policy references. Scope by hotel and effective date before ranking. Preserve source and excerpt metadata through answer assembly. |
| Operations | Validate, propose, apply and roll back an exact simulated strategy. Enforce capabilities and idempotent transitions. |

The MCP client negotiates capabilities and discovers tools before executing calls over private Streamable HTTP. Requests have deadlines. Read operations can retry on transport failures; write operations do not get automatic client retries. Server-side checks enforce actor and hotel scope. The optimization service uses seeded simulation, bounded candidate grids and deterministic filters, with existing rates held fixed.

[MCP client](../../hotel_studio/mcp_client.py) · [Server registrations](../../hotel_studio/mcp_servers.py) · [Decision service](../../hotel_studio/decision_services.py) · [Retrieval](../../hotel_studio/knowledge.py)

## Verification references

The recorded validation covers local state recovery, scope isolation, approvals, rollback and managed specialist routing. The product evidence distinguishes an actual managed SHAP capture, verified managed answers, replay footage and the unverified cancellation-shock follow-up.

[Agent and MCP acceptance](../PROMPT_02_ACCEPTANCE.md) · [Product acceptance and measured evidence](../PRODUCT_QUALITY_ACCEPTANCE.md)
