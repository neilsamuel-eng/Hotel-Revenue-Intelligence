# Tool and API contracts

The table records the original design. The local transport below describes the implemented routes. IDs, roles, approved versions and tenant always come from a verified server session. Validate timestamps in UTC and normalize money to ISO currency.

| Tool or endpoint | Request | Response |
|---|---|---|
| metrics.read | hotel ID, date start/end, metric enum | grain, value, units, collected-at and source |
| cancellation.predict | hotel ID, lead days, intended month, adults, children and nights | probability, model version and validated feature cutoff |
| policies.search | hotel ID, as-of date and query up to 4,000 characters | evidence with document ID, section, effective date, excerpt and stable source; explicit abstention |
| strategy.simulate | hotel scope, dated baseline, candidate rate/limit grid and model references | idempotent strategy ID, baseline and candidate expected net, risk and interval, assumptions |
| POST /investigations | authorized scope, bounded question, client request ID | investigation ID |
| GET /investigations/{id}/events | authorized investigation and optional last event ID | SSE progress, evidence, recommendation, error and terminal result |
| POST /simulated-approvals | exact strategy hash, audit reason and one-time approval token | immutable audit ID and idempotency receipt |

HTTP 401 for invalid identity, 403 for ungranted scope, 409 for mismatched or expired approval, 422 for invalid input and 429 for exhausted quota. Logs record event type and opaque identifiers.


## Local implementation

The API and MCP transport run on separate loopback listeners. HTTP MCP initializes and discovers analytics, models, knowledge and operations. The API derives scoped capabilities after invitation redemption. A transport credential gates all internal HTTP protocol messages. Tool-level credentials scope reads and proposals to the authenticated hotel and scope PMS transitions to authorized writes. Stdio inherits only the local service environment and still checks every tool call.

1. POST `/sessions` with one single-use invitation in the JSON token field. Store the returned Secure, HttpOnly, SameSite cookie. Use the response's CSRF token in the `X-CSRF-Token` header on state-changing requests. Use HTTPS for browser access.
2. POST `/investigations` with `question` and the ISO `stay` date. Optionally provide a previously owned `follow_up` investigation ID. The server charges the invite and global quotas atomically.
3. GET `/investigations/{id}/events` for SSE progress, result and completion. On reconnect, a completed or paused result can be replayed; progress events are not a persistent event log. The checked forecast covers the configured conference hotel on September 1, 2017.
4. POST `/investigations/{id}/approval` with `strategy_hash` and strict boolean `approved`. A response can be applied, declined, or rejected. Approval signs the exact action, strategy ID, hash, actor, hotel and short expiry inside the server.
5. POST `/investigations/{id}/rollback` with the same hash and affirmative approval. Rollback removes only the matching actor's active simulated booking controls. Both mutations produce one auditable outcome and handle replays idempotently.

Public SSE output includes node names, actual tool names, input-derived metrics and source citations. It excludes credentials, session IDs, prompt internals and private reasoning. The static replay fixture is a redacted capture produced by the integration test.

## Reproduce locally

Install the optional `application`, `documents` and `development` groups. Point `HOTEL_DATABASE_DSN` at an isolated local PostgreSQL database or schema and set a privately generated `HOTEL_SIGNING_KEY` of at least 32 bytes. Use the same environment for both processes. Use only a schema owner for local setup or migrations and keep deployment privileges scoped to the application schema. Keep the signing key and DSN outside Git. `HOTEL_DAILY_INVESTIGATIONS` and `HOTEL_MONTHLY_INVESTIGATIONS` default to 50 and 300 respectively. Each invite admits five investigations.

```sh
python -m hotel_studio.serve mcp
python -m hotel_studio.serve api
python -m hotel_studio.invites --hotel city --allow-write --output data/local/invite-token
```

Run the commands in separate terminals where appropriate. The MCP listener defaults to port 8561 and the API defaults to 8560. `HOTEL_MCP_URL` changes the API's internal target within loopback. Launch stdio with `python -m hotel_studio.mcp_servers analytics`. The integration tests verify the Secure cookie attribute and forward the cookie explicitly over isolated loopback; browser TLS termination belongs to deployment.