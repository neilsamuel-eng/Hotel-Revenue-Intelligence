# Stayline high-level design

[System design](SYSTEM_DESIGN.md) · [Low-level design](LLD.md)

## Serving and decision flow

![Multi-agent serving flow and trust boundaries](../images/stayline-agent-architecture.svg)

| Boundary | Responsibilities | Dependencies |
| --- | --- | --- |
| Browser and proxy | Next.js workbench, packaged replay, invite redemption and streamed evidence. Caddy serves the static export and proxies same-origin API requests. | Browser state, Caddy and FastAPI. |
| Orchestration host | FastAPI authenticates and scopes investigations. LangGraph routes selected specialists, joins results, persists checkpoints and pauses for approval. | PostgreSQL, private MCP and the optional Vertex adapter. |
| Model provider | Vertex returns a typed plan, a bounded retry selection or evidence selections. The host validates model output and renders the grounded response. | Verified structured facts and scoped prior context. |
| Private MCP | One service exposes four logical FastMCP servers. Client sessions negotiate capabilities, discover tools and request structured results. | Analytics reads, registered model artifacts, the policy index and operations persistence. |
| Persistence | PostgreSQL keeps investigation ownership, quotas, graph checkpoints, proposals and simulated state. A scoped pgvector index supports policy retrieval. | Parameterized queries and server-side scope checks. |

The supervisor dispatches the analytics, model and policy nodes selected for the question. Each writes its own evidence field. The assessment step routes successful read-only investigations to synthesis and eligible strategy cases to constrained optimization. It can return to dispatch once for selected failed branches. A deterministic critic checks the candidate and can record a proposal for human approval. The approval interrupt persists state so the workflow can resume after an API restart.

## Data and model path

| Layer | Design |
| --- | --- |
| Batch and replay | The licensed booking file feeds PySpark and Delta. Kafka replays simulated booking events, with persistent watermarks, deduplication and quarantine for problematic records. Airflow supports bounded local orchestration. |
| Warehouse | dbt builds separate arrival-cohort and stay-night metrics. DuckDB supplies serving analytics. BigQuery was tested separately using managed Parquet loading and reconciliation. |
| Model lifecycle | Booking-time allowlists and chronological splits constrain feature preparation. Optuna tuning operates within training folds. The model is calibrated and evaluated on later partitions. Local MLflow model versions identify inference artifacts. |
| Knowledge lifecycle | Docling preserves policy structure and table context. Hotel and effective-date filters constrain lexical and vector retrieval before reranking and citation generation. |

[End-to-end system diagram](../images/stayline-architecture.png) · [Data source and attribution](../../DATASETS.md)

## Security and availability

The serving design exposes HTTPS through the proxy. MCP and PostgreSQL remain on an internal network. Operator access uses IAP. Live sessions apply quotas and programmatically scoped tool credentials. Models and policy documents are treated as inputs to bounded operations. Strategy writes require approval bound to the action, actor, expiry and exact strategy hash.

The reference deployment is a single VM with a persistent disk. PostgreSQL checkpoints support process recovery. Availability still depends on that host, and demo recordings remain accessible from the private repository when the VM is stopped.
