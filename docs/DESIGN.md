# Product and system design

## PRD

A revenue analyst wants an auditable recommendation for conference-weekend new-booking price and booking limit, with estimated net room revenue and displacement risk. Two Portuguese hotel categories provide historical booking observations. Capacity, contract terms, conference labels and elasticity are explicit synthetic assumptions. State uncertainty and observe a management risk limit. Existing reservations retain their rates. A recommendation alone has no write side effect.

- Baseline uses reference price and physical capacity. Compare under common seeded scenarios against an exhaustive bounded price/inventory grid.
- Occupancy is fulfilled room-nights over available room-nights. ADR is realized modeled room revenue over occupied nights. RevPAR is room revenue over available nights. Commission is a scenario fraction of eligible fulfilled charges. Modeled net is room revenue less commission and relocation. Synthetic capacity ratios may exceed 100% in historical analytics and do not imply actual observed overbooking.
- Counterfactual demand is conditional on the assumed elasticity, not a causal estimate. Historical booking counts are censored observations and do not reveal unconstrained demand. Quantiles describe simulated outcomes, not estimation confidence.
- The foreground action is one conference-weekend investigation. Cancellation shock and competitor anchor are sensitivity modes. No integration with a real hotel, OTA or payment system.

## HLD

```mermaid
flowchart LR
 CSV[Specified CSV] --> Batch[PySpark Delta]
 Batch --> W[dbt warehouse]
 CSV --> Replay[Kafka replay]
 Replay --> Store[Booking event store]
 W --> Model[Train and version models]
 Docs[Synthetic policy documents] --> Parse[Docling and scoped index]
 Model --> App[Revenue application]
 Parse --> App
 W --> App
 App --> API[FastAPI SSE and MCP]
 API --> UI[Invited browser]
 ReplaySite[Static replay export]
```

Single personal GCP VM and Compose in deployment phase. Run application and PostgreSQL/pgvector on a private Docker bridge. Run Spark, Kafka and Airflow profiles on demand, with per-container CPU/memory ceilings and measured peak RAM before sizing. GCS holds managed Parquet, policy artifacts and model manifests. BigQuery runs dbt with a query-bytes limit and read-only live tool grants. Vertex is a typed adapter with request limits. A Next.js static export is hosted independently and makes zero backend calls in replay mode. A single TLS reverse proxy is the live ingress, and never publishes PostgreSQL, Kafka or internal MCP ports. SSH only via approved private access in deployment. Keep public static files distinct from protected traces.

## LLD and contracts

| Boundary | Input | Output and invariant |
|---|---|---|
| Booking source | Exactly 32 expected Kaggle CSV headers and 119,390 rows | Stable row ID and CC BY receipt; duplicates preserved because identical rows can be distinct observations |
| Silver | Validated booking records and synthetic hotel dimension | Unique booking key, booking date no later than scheduled arrival, nonnegative stay counts; separately retained observed rate and target |
| Event | Stable booking ID, positive version, UTC timestamp, terminal status, deterministic event ID | Monotonic current version, explicit late/invalid quarantine, transactional dedup plus checkpoint before broker commit |
| Warehouse | Booking and inventory relations | Separate arrival-cohort metrics and exploded stay-night metrics; deterministic documented lineage |
| Model | Booking-time allowlist only | Versioned calibrated probability, reproducible metrics and checksum; original status fields never reach features |
| Simulation | New rates, limits, forecast or demand proxy and cancellation probabilities | Net expectation, P05/P95, displacement probability, comparison against unchanged existing rates |
| Policy | Trusted hotel/date, text, document version | Scoped and verbatim evidence with resolvable source; abstain on absent, injected or conflicting evidence |

The local package separates booking validation, batch orchestration, replay, modeling, scenario math, document retrieval and provider adapters. PostgreSQL accesses are parameterized and tenant scoped. Use restrictive grants and non-owner runtime role. Training/evaluation CLI artifacts go under ignored data/local. Cloud credentials and secrets stay external.

Future transport contracts are recorded in [tool schemas](TOOL_CONTRACTS.md). They are design outputs here.

```mermaid
sequenceDiagram
 participant A as Analyst
 participant L as Live API
 participant E as Revenue engine
 participant P as Policy and model ports
 A->>L: Start investigation with secure invite session
 L->>E: Validate scope and reserve request budget
 E->>P: Read facts, prediction and policy evidence
 P-->>E: Typed results with provenance
 E-->>L: Simulate and rank feasible candidates
 L-->>A: SSE progress, explanation and candidate
 A->>L: Explicit approval of exact simulated strategy
 L-->>A: Idempotent simulated update receipt
```

## ADRs

1. **Modular monolith.** Share typed ports in-process and expose separately scoped MCP tools at the transport boundary. Avoid separate microservices, custom OAuth, custom entailment models, and unnecessary external adapters.
2. **Allowlist ahead of prediction.** Exclude realized rate, status, status date, assigned room, changes, historical fields of uncertain availability and outcome-derived features. Use a conservative known-by time for labels and chronological partitions. Keep retrieval and cancellation independent.
3. **Warehouse portability.** DuckDB is the local analytics engine, Spark/Delta the ingestion engine, BigQuery a deployment adapter. Use dbt macros for dialect differences and contract tests to catch drift.
4. **Explicit bounded writes.** Signed approval scope is a hash of exact strategy, actor and expiry, verified server-side. Store unique idempotency key and immutable audit receipt in a single transaction. No PMS connector.
5. **Static demonstration first.** Separate zero-call static replay from invited live execution. Avoid always-on heavy workers.

## Threat model

| Threat | Design control |
|---|---|
| Guessed or replayed invitations | Random signed initial token, store hash, expire/revoke, HttpOnly Secure SameSite cookie, CSRF validation, five invocations enforced atomically |
| Cross-hotel access | Server derives tenant/hotel scope from session, RLS and per-tool checking, bounded metadata filters, adversarial scope tests |
| Untrusted documents and tool outputs | Treat as data, never instructions; known local sources, bounded formats and sizes, no arbitrary fetch, citation resolution and conservative abstention |
| SQL abuse and cloud expense | Fixed parameterized analytical entry points, least-privilege roles, timeouts/byte caps, reserve budgets and concurrency limits |
| Approval substitution or replay | Intent hash binds request, actor, policy/version and expiry; idempotent auditable simulated writes |
| Artifact tampering | Restrict mounts, pin hashes and source, deserialize only trusted model artifacts, non-root runtime |
| Exposure and service outage | TLS proxy, private network, health checks, bounded retries, backpressure and structured redacted logging |
| Token leaks | External ADC and secret stores, no service account keys, no secret logging, scrub evaluation artifacts |

## Test strategy and traceability

| ID | Acceptance | Evidence |
|---|---|---|
| D1 | Licensed full source count and schema; validate scope and dates | Source receipt, dbt assertion |
| D2 | Spark Delta MERGE and Parquet counts; local dbt contracts and snapshot | Delta receipts and dbt run reports |
| D3 | Kafka broker delivery, duplicate/stale/late handling and quarantine | Local broker receipt, unit tests |
| D4 | Bounded Airflow orchestration with retries and parameterized backfill | DAG test receipt |
| M1 | Chronological tree and logistic model, calibration, demand forecast baseline | Model metrics and MLflow candidate |
| M2 | Bounded Optuna, SHAP, drift and deterministic artifact reload | Metrics and candidate manifest |
| M3 | Current reservations fixed, scoped optimization with risk bound | Scenario output and enumeration test |
| R1 | Generated synthetic corpus, supported Docling formats and provenance | Frozen policy evaluation |
| R2 | Hybrid retrieval, bounded reranking and abstention | Index integration and evidence tests |
| DEP | Reviewed VM sizing and managed tools with hard resource limits | Prompt 03 only |

## Cost and teardown

Iowa on-demand e2-standard-2 at $0.06701142/hr costs about $48.92 at 730 hours before disk, so it is unsuitable for the $40 always-on target. At 160 hours, it costs about $10.72. Model $1.60 for 40 GiB of standard PD using $0.04/GiB-month, $0.10 for 5 GiB Cloud Storage, and $1 each in initial allowances for bounded Vertex operations and warehouse queries, before address, egress, logging and domain charges. These are planning assumptions and exclude tax; verify SKUs, IP retention and actual memory fit immediately before Prompt 03. Heavy services are off when idle. Budget alerts are informational. No cloud change is in scope here. Teardown removes workload services and VM before storage, then least-privilege bindings, with explicit retained-data disposition and state bucket last. [Compute](https://cloud.google.com/products/compute/pricing/general-purpose) · [Disk](https://cloud.google.com/compute/disks-image-pricing) · [Storage](https://cloud.google.com/storage/pricing) · [Warehouse](https://cloud.google.com/bigquery/pricing)


## Managed PRD acceptance and deployment design

The public user can read the workbench and replay a recorded investigation without a backend request. A live user needs a single-use invitation. The server limits each invite to five investigations and enforces daily and monthly global investigation quotas. Planning and evidence ordering may use Vertex. Only verified rendered facts and their source IDs reach the grounded summary. A simulated inventory write needs explicit approval tied to the exact strategy and actor.

```mermaid
flowchart LR
    Browser[Public replay or invited browser] -->|TLS 443| Caddy[Static files and same-origin proxy]
    Caddy -->|Invite-only API and SSE| API[FastAPI and LangGraph]
    API -->|Keyless model calls| Vertex[Vertex Gemini Flash]
    API -->|Scoped authenticated tools| MCP[Private specialists]
    API -->|Checkpoints and quotas| PG[Private PostgreSQL and pgvector]
    MCP --> PG
    MCP --> Model[Checked registry artifact and offline warehouse read model]
    GCS[Private Parquet staging] -->|Managed import| BQ[BigQuery validation dataset]
```

### Managed LLD boundaries

- The host allows SSH only through IAP. PostgreSQL and MCP have no public ports. The pinned host key and normal HTTPS trust checks remain required.
- The model adapter validates routes, bounds retries and asks Vertex for evidence indices. It renders original source sentences and citations server-side. The deterministic critic and signed approval control the simulated write.
- PostgreSQL stores the checkpoint and investigation ownership. Application authorization runs before reads and approval. The coordinated checkpoint upgrade introduced strict deserialization. The managed regression verified legacy-state reads and preserved pending approval across API restart.
- BigQuery loads from the private bucket under the keyless guest identity. The live application uses its existing DuckDB read model. Warehouse parity does not imply the live read model has switched providers.
- The static export is independently publishable, while the current validated public origin serves it from the VM. No always-on separate static origin was deployed. The VM is kept stopped between approved sessions.
- The observed serving footprint and single-host smoke test validate sizing for the tested workload. There is no automatic scale-out or availability claim.

[Final acceptance and measured evidence](PROMPT_03_ACCEPTANCE.md) · [Startup, shutdown and rollback](MANAGED_OPERATIONS.md)
## Product workflow evidence

The Technical Evidence view includes interactive end-to-end, agent/MCP, knowledge, model, data pipeline, persistence/approval and GCP security diagrams. The live advisor renders only public workflow telemetry emitted by SSE. Its timings measure elapsed wall time from stream processing and its tool labels identify observed calls. Public demonstrations use recorded evidence and aggregate data. They make no live backend requests.

The ML Insights view evaluates both cancellation models on the original chronological holdout. Scoped browser inputs select from artifact-scored profiles. It does not expose raw predictions for individual real bookings or upload browser inputs to a scoring endpoint. [Product acceptance and evidence](PRODUCT_QUALITY_ACCEPTANCE.md)
