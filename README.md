# Stayline | Hotel Revenue Intelligence

Stayline helps a hotel revenue analyst evaluate a conference-weekend room rate and booking limit. It combines booking history, cancellation-risk estimates, and hotel policies to compare expected net room revenue and guest displacement. A recommendation explains its sources and assumptions. Applying it requires approval and affects only simulated inventory.

![Stayline ML Insights showing chronological holdout diagnostics and feature importance](docs/images/stayline-ml-desktop.png)

[Mobile ML Insights screenshot](docs/images/stayline-ml-mobile.png) · [System design](docs/DESIGN.md) · [Acceptance results](docs/PROMPT_03_ACCEPTANCE.md) · [Deployment guide](docs/MANAGED_OPERATIONS.md) · [Security review](docs/SECURITY_MAINTENANCE.md)

## Walkthrough recordings

All four WebM files are stored in this private repository. Download them while signed into an authorized GitHub account and open them in a browser or media player. Playback is independent of the Google Cloud VM.

| Recording | What it shows |
| --- | --- |
| [Recruiter walkthrough](ui/public/walkthroughs/recruiter.webm) | Dashboard, ML diagnostics, decision workflow and guided replay. |
| [Technical architecture walkthrough](ui/public/walkthroughs/architecture.webm) | Interactive diagrams for agents, MCP, retrieval, data, ML and deployment. |
| [Managed agent demonstration](ui/public/walkthroughs/managed-evidence.webm) | A replay of actual managed answers, including the unanswered follow-up and the expected refund abstention. |
| [Live SHAP agent execution](ui/public/walkthroughs/managed-shap-live.webm) | Authenticated browser capture of the real Vertex-planned investigation. Lead time ranked first at 0.4965 mean absolute SHAP in model-output units. |

## Demonstrated capabilities

- **Revenue analytics.** Ranks booking channels by observed room revenue and shows the booking period and source. The dashboard withholds modeled RevPAR when synthetic room capacity is inconsistent with the observed data.
- **ML and forecasting.** Compares Logistic Regression with calibrated LightGBM on a chronological holdout. The registered model supplies risk estimates, and the live SHAP capture explains what its strongest feature attribution means.
- **AI Revenue Advisor.** Routes to analytics, model, and policy specialists. The recordings show numerical answers, citations, an explicit abstention and a simulated strategy that requires human approval.

## Architecture

![Stayline architecture showing Vertex AI and LangGraph orchestration, parallel analytics, model and policy specialists through private MCP, and the supporting data, ML and retrieval pipelines](docs/images/stayline-architecture.png)

The advisor streams results through FastAPI. LangGraph and Vertex AI select which private MCP specialists to run in parallel. DuckDB serves analytics, MLflow supplies registered models, and Docling with pgvector supports policy retrieval. PostgreSQL persists scoped checkpoints and audit records. BigQuery was validated separately. [System design](docs/DESIGN.md)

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

The owner accepted the cancellation-shock follow-up as a portfolio limitation. Six of seven recommended investigations produced verified managed outcomes. The live conference prerequisite in the last review stopped during planning, leaving the follow-up unverified. The registered model separately produced a cancellation-shock estimate, and the managed replay labels the missing live result. These historical measurements and synthetic simulations do not substantiate current hotel demand or real-world revenue uplift.

The recordings and static export are the portfolio entry points. The managed endpoint and operator access details stay in private operational configuration. See the [product acceptance evidence](docs/PRODUCT_QUALITY_ACCEPTANCE.md) and [deployment and restart instructions](docs/MANAGED_OPERATIONS.md).
