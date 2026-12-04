# Stayline system design

[High-level design](HLD.md) · [Low-level design](LLD.md) · [Product and design history](../DESIGN.md)

## Business decision and scope

Stayline helps a hotel revenue analyst choose a new-booking rate and limit for a conference weekend. It combines observed booking history, calibrated cancellation estimates, demand forecasts and synthetic hotel policies. The result compares expected net room revenue and displacement risk under explicit assumptions. Existing reservations keep their rates. Human approval gates changes to simulated inventory.

The historical dataset contains two hotel categories. Capacity, commissions, event labels and elasticity are scenario inputs. Historical booking counts are censored observations. A simulated uplift measures a difference between assumptions in a scenario and provides no estimate of causal revenue impact.

## Product workflows

| Workflow | Inputs | Evidence and decision |
| --- | --- | --- |
| Revenue analytics | Hotel, reporting period and question | Warehouse measures and channel tables with units, observation windows and source references. ADR uses occupied room nights. RevPAR is withheld when the assumed available capacity is incompatible with observed occupancy. |
| Risk and demand | Booking-time features or arrival date | Versioned cancellation probabilities, SHAP attributions and a demand forecast. Explainability reflects model behavior. |
| Policy investigation | Hotel, effective date and question | Scoped evidence from trusted policy documents, cited excerpts or explicit abstention. |
| Conference strategy | Forecast, historical context, policy and risk limits | Seeded Monte Carlo comparison of bounded rates and booking limits, with expected revenue and displacement risk. The analyst can approve or decline the exact proposed change. |
| Follow-up | Explicit reference to a completed scoped investigation | Selected prior context informs a new investigation. The cancellation-shock managed follow-up remains an accepted limitation. |

## Architecture decisions

- **Keep the serving path small.** FastAPI hosts the LangGraph workflow and reaches specialist tools over private MCP. Heavy data processing and model training follow a separate path.
- **Separate live execution and portfolio replay.** The browser can display bundled aggregates and recorded evidence without backend requests. Live investigations require an invitation and server-side quotas.
- **Bind actions to approved evidence.** The model selects routes and evidence. Deterministic code checks strategy feasibility and provenance, then the approval and store boundaries enforce ownership, expiry, and idempotent simulated writes.
- **Keep warehouse claims precise.** DuckDB serves advisor analytics. A separate BigQuery load and reconciliation validated warehouse portability. The managed check provides evidence for the tested inputs and queries.
- **Preserve reproducibility.** Version model artifacts and retain chronological evaluation, policy fixtures and source provenance. Keep operational inputs and credentials outside the repository.

## Acceptance and limitations

The project verified six of seven recommended managed investigations and separately demonstrated a genuine SHAP investigation. Lead time ranked first on the cancellation holdout at 0.4965 mean absolute attribution in model-output units. The accepted cancellation-shock limitation remains visible in the release evidence. The reference deployment used one host. The project has no sustained-load or high-availability measurements.

[Product acceptance](../PRODUCT_QUALITY_ACCEPTANCE.md) · [Deployment acceptance](../PROMPT_03_ACCEPTANCE.md) · [Security maintenance](../SECURITY_MAINTENANCE.md)
