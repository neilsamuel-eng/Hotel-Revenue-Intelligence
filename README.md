# Stayline | Hotel Revenue Intelligence

Stayline helps a hotel revenue analyst evaluate a conference-weekend room rate and booking limit. It combines booking history, cancellation-risk estimates, and hotel policies to compare expected net room revenue and guest displacement. A recommendation explains its sources and assumptions. Applying it requires approval and affects only simulated inventory.

![Stayline ML Insights showing chronological holdout diagnostics and feature importance](docs/images/stayline-ml-desktop.png)

[Mobile ML Insights screenshot](docs/images/stayline-ml-mobile.png) · [System design](docs/DESIGN.md) · [Acceptance results](docs/PROMPT_03_ACCEPTANCE.md) · [Deployment guide](docs/MANAGED_OPERATIONS.md) · [Security review](docs/SECURITY_MAINTENANCE.md)

## Demonstration Videos

All four WebM files are stored in this private repository. Download them while signed into an authorized GitHub account and open them in a browser or media player. Playback is independent of the Google Cloud VM.

| Recording | What it shows |
| --- | --- |
| [Product walkthrough](ui/public/walkthroughs/recruiter.webm) | Dashboard, ML diagnostics, decision workflow and guided replay. |
| [Technical architecture walkthrough](ui/public/walkthroughs/architecture.webm) | Interactive diagrams for agents, MCP, retrieval, data, ML and deployment. |
| [Recorded agent demonstration](ui/public/walkthroughs/managed-evidence.webm) | A replay of actual managed answers, including the unanswered follow-up and the expected refund abstention. |
| [Genuine live SHAP execution](ui/public/walkthroughs/managed-shap-live.webm) | Authenticated browser capture of the real Vertex-planned investigation. Lead time ranked first at 0.4965 mean absolute SHAP in model-output units. |

## Demonstrated capabilities

- **Revenue analytics.** Ranks booking channels by observed room revenue and shows the booking period and source. The dashboard withholds modeled RevPAR when synthetic room capacity is inconsistent with the observed data.
- **ML and forecasting.** Compares Logistic Regression with calibrated LightGBM on a chronological holdout. The registered model supplies risk estimates, and the live SHAP capture explains what its strongest feature attribution means.
- **AI Revenue Advisor.** Routes to analytics, model, and policy specialists. The recordings show numerical answers, citations, an explicit abstention and a simulated strategy that requires human approval.

## Stayline — System Architecture

![Stayline multi-agent workflow showing Vertex AI planning, parallel analytics, model and knowledge specialists, four private MCP servers, evidence evaluation, bounded replanning, and checkpointed approval](docs/images/stayline-agent-architecture.svg)

The LangGraph supervisor uses Vertex AI to classify intent and select tools. The selected specialists run in parallel, then typed state routes evidence to a cited answer, one bounded replan, or Monte Carlo strategy selection. A deterministic critic validates the proposal before a person can approve simulated execution. PostgreSQL checkpoints support resumption, and rollback requires explicit approval.

[System design and data engineering](docs/DESIGN.md) ? [End-to-end system diagram](docs/images/stayline-architecture.png)

## Technical Design Documentation

| Document | Coverage |
| --- | --- |
| [System Design](docs/design/SYSTEM_DESIGN.md) | Business workflows, scope, architecture decisions and limitations. |
| [High-Level Design](docs/design/HLD.md) | Serving components, trust boundaries, data and model pipelines, and deployment model. |
| [Low-Level Design](docs/design/LLD.md) | APIs, typed graph state, MCP registrations, approval and state recovery. |

## Measured results

| Gate | Observed result |
| --- | --- |
| Managed warehouse | 119,390 booking rows and two inventory rows reconciled. The capped validation query reported zero billed bytes. |
| Cancellation prediction | Chronological LightGBM holdout PR-AUC 0.381, ROC-AUC 0.669, Brier 0.184. |
| Arrival forecast | Seasonal-naive holdout WAPE 23.82%; the selected tree achieved 24.69%. |
| Policy retrieval | Five of five expected sources and citations, and three of three required abstentions on the frozen local cases. |
| Live Vertex Advisor | Three distinct policy, analytics and strategy paths took 4.984, 7.000 and 8.406 seconds in individual runs. One controlled forecast failure triggered one successful replan. |
| Security regression | 15 Python tests and three browser tests passed. The upgrade preserved 45 managed checkpoint rows and a live investigation survived an API restart through approval and simulated rollback. |

The conference comparison is a seeded simulation. Capacity, pricing elasticity, commission, policy and events are synthetic assumptions. Historical results do not establish real-world revenue uplift or current hotel demand. The security audit records residual advisories and their reachability. This is a single-host deployment with no high-availability or sustained-load claim.

## Develop and deploy

See [dataset acquisition and attribution](DATASETS.md) and the [local runtime instructions](docs/PROMPT_03_ACCEPTANCE.md#reproduce-the-local-runtime). Use Python 3.11 or 3.12. Spark and Airflow development use Linux or WSL with Java 17. The repository includes the serving dependency lock and Terraform source. Keep raw bookings, trained artifacts, runtime credentials, saved plans and state outside Git. [Deployment and rollback](docs/MANAGED_OPERATIONS.md)



## Known limitations

The cancellation-shock follow-up remains a known release limitation. Six of seven recommended investigations produced verified managed outcomes. The live conference prerequisite in the last review stopped during planning, leaving the follow-up unverified. The registered model separately produced a cancellation-shock estimate, and the managed replay labels the missing live result. These historical measurements and synthetic simulations do not substantiate current hotel demand or real-world revenue uplift.

The recordings and static export are available independently of the managed deployment. The managed endpoint and operator access details stay in private operational configuration. See the [product acceptance evidence](docs/PRODUCT_QUALITY_ACCEPTANCE.md) and [deployment and restart instructions](docs/MANAGED_OPERATIONS.md).
