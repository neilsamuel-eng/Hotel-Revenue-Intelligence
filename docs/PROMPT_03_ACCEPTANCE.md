# Prompt 03 final independent acceptance

**Overall verdict: PASS for the verified deployment scope.** The approved personal deployment and bounded managed business workflow passed on December 3, 2026. The VM and all serving workloads were stopped after validation. The exact saved plan applied 24 additions with zero changes or destroys. No separate host or domain was registered.

| Requirement | Verdict | Evidence |
| --- | --- | --- |
| Prompt 01 data contracts, event-time replay, MLflow and leakage-safe training | PASS | Independent local evidence covers the full data contract, Kafka watermark recovery, versioned registry artifacts and chronological fit boundaries. Managed inference loaded model version 1. Historical training and replay were reused. [Prompt 01 review](PROMPT_01_ACCEPTANCE_REVIEW.md) |
| Prompt 01 optimization and knowledge grounding | PASS | Bounded simulation and risk rules were covered locally. The existing policy corpus produced a managed cancellation citation. Managed strategy grounded the result in the registered model and inventory policy. [Design](DESIGN.md) |
| Prompt 02 supervisor, specialists and MCP | PASS | Independent local protocol evidence covers discovery, negotiation, resources, reusable prompts, parallel barriers, cancellation and typed arguments. Managed model selected three distinct routes, executed real MCP and completed one bounded forecast retry after an injected read failure. [Prompt 02 review](PROMPT_02_ACCEPTANCE.md) |
| Prompt 02 persistence, scoped memory and safe writes | PASS | Managed checkpoint survived API restart with approval pending. The follow-up without a date was admitted from the existing context. Cross-tenant read was 404, missing CSRF was 403 and wrong strategy hash was 409. Apply replayed, both rollback submissions returned rolled back, and the sixth investigation received 429. |
| Prompt 03 UI, public static and accessibility | PASS | Trusted Chromium desktop and 390 px mobile each opened three public routes without overflow or backend calls. The existing full interaction and automated accessibility suite is local evidence. [Desktop screenshot](images/stayline-desktop.png) and [mobile screenshot](images/stayline-mobile.png). |
| Prompt 03 public HTTPS and private connectivity | PASS for issuance and access | The validation endpoint returned 200 with browser-trusted TLS 1.3 and health returned healthy. IAP works after guest SSH initialization with a pinned native SSH connection. The earlier public TLS failure was a blank guest host setting that made Caddy select localhost. Real certificate renewal was not observed. |
| Prompt 03 managed GCS, BigQuery, inference and retrieval | PASS | The keyless guest verified both managed relations, 119,390 bookings and two inventory rows. Reconciliation query limit was 32 MiB and reported zero billed bytes. Real MCP ran warehouse, registered model and policy tools. The live analytics tool uses its existing DuckDB read model. BigQuery parity here is the separate bounded staging and reconciliation check. |
| Prompt 03 production Vertex and SSE | PASS | Live policy, channel and conference cases streamed grounded answers via SSE in 4.984, 7.000 and 8.406 seconds. The exact evidence text is rendered from fact indices chosen and ordered by Vertex. A model can reject or select the supplied facts and cannot supply unsupported summary sentences. Two focused adapter tests passed after the change. |
| Prompt 03 infrastructure, limits and recovery | PASS for bounded scope | Firewall, keyless IAM, workload users, persistence, invitation quota and container limits matched the approved design. The four serving containers used about 965 MiB at a low-load sample. No sustained load test, autoscaling, or multi-zone availability was established. The stopped VM remains the single serving host. |
| Prompt 03 security release gate | PASS for verified scope | Coordinated security upgrades and regression preserved 45 managed checkpoint rows and passed a genuine Vertex investigation with API restart and simulated rollback. Residual findings and their reachability remain documented. [Final security review](SECURITY_MAINTENANCE.md) |
| Optional separate static host | NOT DEPLOYED | The static export is separable and the live endpoint used the approved VM. The validated hostname is offline while the VM is stopped. Always-on publishing would require an authorized personal static hosting destination. |

## Costs and final resource state

The measured BigQuery reconciliation reported zero billed bytes. Available Vertex log lines contain ten successful calls across the revised API and bounded replan. Using the approved pricing, these lines represent roughly $0.022 of inference. Earlier policy diagnostics were not included in this subtotal, and final invoiced charges were unavailable. The last activation lasted 17 minutes 41 seconds, with several short prior boot and connection attempts. Total estimated direct validation usage remained comfortably below $2. The retained 24 resources leave an estimated $5.35 per month planning idle floor and a $28.07 per month active-use estimate at 160 VM hours. Neither estimate is a provider spending cap.

Compose stopped all four serving containers and the interrupted diagnostic job. Compute Engine independently confirmed the VM was `TERMINATED` at 7:05:48 PM Pacific. The private buckets and staged data, attached IPv4, VM disk and warehouse dataset remain. No change was made to budget settings. [Operations and recovery](MANAGED_OPERATIONS.md) · Sanitized managed evidence (private receipt retained locally)

## Reproduce the local runtime

The UI build consumes the aggregate snapshot. The serving mount contains the already validated DuckDB, licensed input, Docling policy chunks, offline reranker and registry bundle. The release verifies policy, model and model-report hashes before use. The snapshot is safe for public static distribution because it contains aggregates, recorded decision output and public synthetic policy references.

```powershell
$env:PYTHONPATH="$PWD"
.venv/Scripts/python.exe scripts/export_workbench.py
.venv/Scripts/python.exe scripts/stage_serving.py
.venv/Scripts/python.exe scripts/local_serving_env.py
npm --prefix ui ci
npm --prefix ui run build
docker compose -f compose.serving.yaml --env-file data/local/serving.env build
docker compose -f compose.serving.yaml --env-file data/local/serving.env up -d --wait
& ./scripts/check_serving_browser.ps1
```

Local TLS uses Caddy's private CA. The browser validation explicitly trusted it only for the test; no OS trust settings changed. Stop the stack with `docker compose -f compose.serving.yaml --env-file data/local/serving.env stop` to retain volumes. The cloud approval packet (private receipt retained locally) covers managed startup, shutdown, rollback and separately authorized teardown.

## Guided demonstration and interview notes

1. Switch hotel and month on Overview, then export the matching aggregate CSV.
2. Inspect a date in the pricing calendar and compare levels of historical cancellation risk in Demand & Risk.
3. In Decision Center, switch between conference, cancellation shock and competitor-rate simulations. Review the baseline, demand assumptions, net revenue interval and displacement probability.
4. Play the recorded investigation in Revenue Advisor. Explain the parallel evidence paths and the independent validator before the approval pause.
5. Use a fresh invite on an active live service to approve and roll back the simulated change. Discuss how authorization, exact proposal hashing, the checkpoint and audit transaction interact.
6. Use Technical Evidence to explain data provenance and model scope. The forecast applies to a single existing conference case. Historical synthetic capacity can differ from real hotel inventory. The static replay can run without backend connectivity.