# Project progress

## Prompt 03 — managed and security acceptance PASS

The approved SHA-256 plan applied 24 additions, zero changes and zero destroys. Public HTTPS, desktop/mobile, BigQuery reconciliation, three real Vertex/MCP paths, bounded replanning, checkpoint restart, tenant and quota denials, approval and simulated rollback all ran. Compose stopped and Compute Engine verified TERMINATED. The original package audit flagged the default checkpoint serializer. The coordinated upgrade and managed regression closed that blocker. Keep the VM stopped between authorized sessions. [Final acceptance](PROMPT_03_ACCEPTANCE.md), runtime evidence (private receipt retained locally), [security review](MANAGED_SECURITY_REVIEW.md), [operations](MANAGED_OPERATIONS.md).

## Prompt 02 strict acceptance audit — PASS

Selective specialist dispatch and failure-only replanning, inherited stay dates with scoped follow-up, and MCP schema resources were corrected and revalidated. Three focused tests passed, and the affected real MCP/PostgreSQL end-to-end test passed after an API restart. Latest local latency was 10.670 seconds for the cold conference run and 5.532 seconds for follow-up. Local routing and response construction are deterministic. Vertex evaluation remains deployment work.

[Requirement-by-requirement audit](PROMPT_02_ACCEPTANCE.md#strict-source-audit--pass), latest receipt (private receipt retained locally), [redacted replay](evidence/conference-replay.json). The local PostgreSQL validation process was stopped. Prompt 03 has not started.

## Prompt 02 — local acceptance PASS

Completed December 3, 2026 in approximately 20 minutes. Negotiated 14 tools across four real internal MCP servers and tested stdio plus Streamable HTTP. The LangGraph investigation used real warehouse, registered model and policy data, streamed progress and a cited recommendation, resumed from PostgreSQL after API restart and valid approval, and applied and rolled back one simulated booking strategy. Duplicate writes replayed their existing receipts. Read-only, cross-hotel, malformed, wrong-hash, injection, insufficient-evidence, quota and injected tool-outage cases passed.

Six focused tests and the separate monthly transaction test passed. The cold conference run measured 13.295 seconds and the cancellation-shock follow-up measured 3.989 seconds. [Independent review](PROMPT_02_ACCEPTANCE.md), protocol and audit receipt (private receipt retained locally), [redacted static replay](evidence/conference-replay.json), [local operation](TOOL_CONTRACTS.md).

Prompt 01 data, model and warehouse validation evidence was reused. The local PostgreSQL validation runtime was stopped. No cloud resources were provisioned. Prompt 03 has not started.


## Prompt 01 acceptance recheck — PASS

Closed all four mandatory findings from the independent review on December 3, 2026. SQLite-backed MLflow registered and resolved model version 1, and two isolated versions remained independently loadable. Fold-only preprocessing passed the row-membership test and the new holdout run reproduced PR-AUC 0.3807, ROC-AUC 0.6693 and Brier 0.1836. The transactional watermark passed persistent restart and Kafka replay. Structured Docling passages passed the eight unchanged frozen cases, independent table/unsupported-facet development cases and local PostgreSQL tenant isolation.

Seven focused tests and Ruff passed. The three policy tests and both retrieval integrations passed again after the final grounding change. Existing Spark, dbt and Airflow evidence was reused. No cloud work ran. Prompt 02 has not started. See [review and supporting evidence](PROMPT_01_ACCEPTANCE_REVIEW.md).

## Prompt 01 — prior local execution record

Completed December 3, 2026, in approximately 30 minutes of wall-clock work against the 180-minute timebox. Read the project rules, README, dataset specification, roadmap and prompt before implementation. Work stayed in the personal Hotel-Revenue-Intelligence repository. No GCP calls, provisioning, commits or pushes were performed. Prompt 02 has not started.

| Gate | Verdict | Command and observed evidence |
|---|---|---|
| Product, architecture, contracts and security design | PASS | [Design, ADRs and traceability](DESIGN.md), [transport contracts](TOOL_CONTRACTS.md). The reviewed architecture uses one VM, private Compose networking and scheduled/on-demand heavy profiles. |
| Licensed source and contracts | PASS | `python -m hotel_studio.bookings`. Validated 119,390 rows and 32 columns, dates, checksum and attribution. Preserved 31,994 source duplicates as independent records because no stable source ID exists. Four missing child counts were explicitly imputed. [Source receipt](evidence/source-receipt.json) |
| Spark Delta and Parquet | PASS | `bash scripts/check_warehouse_runtime.sh` ran 500, 520 and 520 rows in WSL; `bash scripts/check_full_warehouse.sh` produced all 119,390 Silver rows after a dimension join. Two hotel partitions contain 79,330 city and 40,060 resort bookings. The replay made zero inserts and zero updates. [Incremental receipts](evidence/delta-reconciliation.jsonl), [transaction metrics](evidence/delta-operations.json), [full receipt](evidence/delta-full.json) |
| dbt, DuckDB, BigQuery adapter | PASS locally | `dbt build --project-dir warehouse --profiles-dir warehouse --target local` passed 17/17 nodes against full Delta-derived Parquet, including a fact contract, eight data tests and an SCD2 inventory snapshot. `dbt docs generate` generated lineage. Credential-free `dbt parse --target bigquery` completed using the BigQuery adapter. dbt runs (private receipt retained locally), [lineage](evidence/dbt-lineage.json) |
| Kafka replay, checkpoint and failure handling | PASS | `bash scripts/check_kafka.sh` used a loopback Kafka 3.9 broker. Applied 20 lifecycle events for 10 bookings; a separate consumer group replayed all 20 with no reapplication. Unit assertions covered duplicate IDs, stale versions, late events, conflicts and malformed records. Rejections are retained in a durable SQLite dead-letter table. [Broker receipt](evidence/kafka-replay.txt), [unit tests](../tests/test_domain.py) |
| Airflow backfill | PASS | `airflow dags test booking_warehouse 2025-01-01` with an explicit arrival date range and 520-row limit. All three tasks passed, including 17/17 warehouse nodes. [DAG evidence](evidence/airflow-receipt.txt) |
| Cancellation prediction and reproducibility | PASS | `python -m hotel_studio.training` ran four Optuna trials, separate chronological calibration and holdout, SHAP, drift diagnostics, file-backed MLflow tracking, a checksum-addressed candidate manifest and artifact reload. LightGBM PR-AUC 0.3807, ROC-AUC 0.6693 and Brier 0.1836; logistic 0.3320, 0.5913 and 0.1944. [Model metrics](evidence/model-metrics.json) |
| Daily arrival-cohort forecast | PASS | Histogram gradient boosting and seasonal naive evaluated on 56 untouched days. Validation selected the tree; on the holdout seasonal naive MAE/WAPE were 25.48/23.82%, while tree MAE/WAPE were 26.42/24.69%. There is no claim of forecast superiority. [Forecast metrics](evidence/model-metrics.json) |
| Conference recommendation and safety bounds | PASS | `python -m hotel_studio.scenarios` ran the conference, cancellation-shock and competitor-rate scenarios. At the synthetic baseline of EUR 150 and 100 bookings, expected net is EUR 9,336.22; the modeled recommendation EUR 200 and 112 bookings yields EUR 13,872.89 with zero displacements observed in the seeded draws. Existing rates are fixed and the difference is a simulated counterfactual. Tiny-grid and infeasibility tests passed. [Scenario evidence](evidence/conference-simulation.json) |
| Policy ingestion and retrieval | PASS locally | `python -m hotel_studio.knowledge_evaluation --reranker data/local/reranker` parsed 10 synthetic HTML documents via Docling, including inventory tables, and ran the pinned offline cross-encoder. Frozen results: 5/5 positive source recalls, 5/5 exact grounded citations and 3/3 expected abstentions. Evaluation measured extractive support and provenance. [Frozen inputs](../evals/policy_cases.json), [cross-encoder evaluation](evidence/policy-cross-encoder-evaluation.json) |
| PostgreSQL hybrid retrieval and isolation | PASS locally | `python scripts/check_policy_store.py --operator <local-user>` used actual PostgreSQL 16 and pgvector. HNSW and full-text indexes were present, repeated ingestion left 10 rows, and all eight non-owner RLS checks withheld the other tenant's records. Temporary server was stopped after verification. [Database evidence](evidence/postgres-policy-check.json) |
| Local code and Compose | PASS | Ruff lint and formatting, four pytest tests, and `docker compose --profile storage --profile streaming config --quiet` passed. Docker registry pulls returned EOF, so actual Kafka and PostgreSQL runtime validation ran in isolated local WSL. Windows Spark lacked native Hadoop support, so Spark ran there as well. [Pytest](evidence/pytest.txt) |
| Managed BigQuery, Vertex, networking, deployment and end-to-end transport | DEFERRED by roadmap | Live BigQuery/Vertex and GCP deployment are reserved for approved Prompt 03 work. The MCP, invitation, approval and SSE contracts are inputs for Prompt 02. No live GCP validation was performed. |
| Optional expansions | DEFERRED | Additional estimators, automated retraining and advanced RAG modes are optional. Core remains reproducible with the provided interfaces. |

### Resume

Use the commands in [README](../README.md). Data, local model artifacts, runtime logs and credentials stay outside Git via ignore rules. The frozen policy cases and verified summaries are under versionable paths. Continue with the existing warehouse, prediction, optimization and policy contracts when Prompt 02 is requested.
## Prompt 03 managed deployment checkpoint

The operator approved the exact plan and up to $2 of managed validation. Personal CLI and ADC identity were reverified. Terraform applied only SHA-256 `219d55a2c66b1a782d15779f372da4e14eef5b1613dfa916962caead1acd8e70`, with **24 additions, zero changes and zero destroys** in `the isolated hotel project`. Private release configuration, registered model bundle and the two warehouse inputs were uploaded. The original deployment checkpoint preceded the TLS and runtime acceptance. The final results appear above. The raw apply log remains in ignored `data/local/hotel-terraform-apply.log`.

## Security maintenance checkpoint — PASS

The coordinated LangGraph/checkpoint/PostgreSQL and MCP security upgrade passed local and managed regression, including **15 Python tests**, **three desktop/mobile/accessibility browser tests**, legacy checkpoint compatibility, and an existing-volume pgvector migration. The patched guest retained 45 checkpoint rows, decoded five legacy checkpoints, and completed genuine Vertex execution, API restart, scoped follow-up, approval and simulated rollback. The VM is **TERMINATED**. Residual scanner advisories are documented with their versions and reachability. [Security review](SECURITY_MAINTENANCE.md) · Evidence (private receipt retained locally) · [Prompt 03 acceptance](PROMPT_03_ACCEPTANCE.md).
## Product-quality upgrade

Deployed the ML Insights, architecture, quota, workflow telemetry and answer-grounding update on the existing VM. Six of seven recommended managed cases produced verified outcomes. Full acceptance remains incomplete on the managed cancellation-shock follow-up and live screen recordings of all questions. [Product acceptance](PRODUCT_QUALITY_ACCEPTANCE.md).

## Final bounded product review

Authenticated Vertex SHAP passed with lead time at 0.4965 mean absolute attribution in 3.707 s. Three of four approved Vertex calls were observed. The cancellation-shock prerequisite returned model_unavailable, leaving the fresh authenticated follow-up and complete live recording coverage unverified. Overall verdict remains FAIL. [Final audit](PRODUCT_QUALITY_ACCEPTANCE.md#final-bounded-managed-review).

## Portfolio release

Owner accepted the unverified cancellation-shock follow-up for private GitHub publication. The historical managed test verdict remains FAIL. The release includes four VM-independent videos and retains the original managed evidence. No application development or Vertex execution was performed for publication.