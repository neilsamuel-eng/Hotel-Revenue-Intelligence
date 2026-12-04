# Stayline product-quality acceptance

**Verdict: FAIL for full release acceptance.** The product update ran on the existing personal deployment. Six of seven recommended questions produced verified managed outcomes. The missing case is the authenticated cancellation-shock follow-up. The first managed release withheld the strategy answer even though optimization and validation succeeded. The corrected release returned the validated strategy with a real Vertex-selected citation. Browser capture of that result failed while reading the SSE response body; the exact answer was recovered from its PostgreSQL checkpoint. No successful follow-up or complete live browser recording was fabricated.

| Question | Actual managed result |
| --- | --- |
| Which booking channels generate the highest revenue for City Hotel? | TA/TO €12,207,639.31, Direct €1,677,385.22, Corporate €476,377.69, GDS €33,007.96, Undefined €0.00. Arrival cohorts from 2015-07-01 through 2017-08-31. Warehouse booking facts joined to the source channel labels. |
| What is the cancellation deadline? | Flexible rates can be cancelled without penalty until 48 hours before arrival. The first night is charged after the deadline. Cited city-cancellation.html. |
| What risk range is assigned to synthetic booking profiles? | 25.3%–39.4% in three synthetic examples for 2017-09-01. Cited the registered model version 1. |
| How many bookings are forecast for City Hotel on September 1, 2017? | 187.5 bookings. Cited the registered model. The forecast applies to that arrival cohort. |
| How should we set nightly rate and booking limit for the conference weekend? | €200.00 per night, 112 bookings, expected net room revenue €13,872.89, modeled displacement risk 0.0% for 2017-09-01. The live result paused for approval. |
| What if there is a cancellation shock? | Managed follow-up remains unverified. The initial run could not proceed from a response that failed acceptance. Local PostgreSQL integration verified scoped follow-up, restart persistence and approval/rollback. |
| How many business days does a refund take to reach my card? | Expected abstention. No processing-time claim was made. |

[Managed answer receipt](evidence/stayline-product-answer-review.json)

## Product verification

- Historical channel ranking uses the actual revenue and counts over the requested arrival period and displays them in a sourced table. Channel bookings include cancellations. Advisor copy distinguishes policy and analytics answers, and the live map uses actual SSE stage updates, tools and measured elapsed time.
- The previous City Hotel August 2017 KPI used €910,577.35 across 6,769 occupied nights. ADR remains €134.52. Assumed capacity supplied only 3,100 available nights and was exceeded on all 31 days. The former €293.73 modeled RevPAR is invalid. The UI withholds RevPAR and the dbt mart returns NULL for infeasible periods. The rebuilt stay mart and new dbt capacity test passed on an isolated warehouse copy.
- ML Insights regenerates ROC, PR, calibration and the 50% confusion matrix from the original chronological holdout. Logistic Regression was reconstructed with the original training inputs and checked against the prior metrics. LightGBM predictions use the registered artifact and calibrator. Browser interactions select from actual batch-scored synthetic examples. Training data and row-level outcomes remain private.
- Five investigations per invite and global limits remain server-side. The UI reads the remaining count from authenticated responses. Public self-service was evaluated and was left disabled. Opening invite issuance to anonymous users would remove the current operator control against abuse and add a spending exposure.
- Fifteen Python tests passed, including actual local PostgreSQL and MCP, cross-user scoping, quota enforcement, memory, human approval and simulated rollback. Three existing browser tests passed, and the new mobile ML/architecture test passed with axe. Production build, Ruff and the targeted dbt mart and quality test passed.
- The recruiter and technical walkthroughs are browser recordings in public mode with no API traffic. The managed evidence video replays complete recorded answers and marks the failed follow-up. It is not a screen recording of every live investigation.

[Desktop ML screenshot](images/stayline-ml-desktop.png) · [Mobile ML screenshot](images/stayline-ml-mobile.png)

## Remaining validation

The bounded managed pass used at most 13 of the 15 reserved model calls, including investigation planning and response selection. Two calls remain. Re-running a strategy then its scoped follow-up under one fresh authenticated session can require four. Request the additional calls before that replay. Complete live screen captures of all recommended questions require a separately bounded run. No Terraform, billing or repository visibility changed.
All three walkthrough assets returned HTTP 200 over trusted HTTPS. The testing window closed at 8:54 PM Pacific with the VM independently confirmed TERMINATED. The verified public hostname becomes reachable when the existing deployment is started. Invoiced cost totals were unavailable.

## Final bounded managed review

**Overall verdict: FAIL.** The live SHAP explanation passed. The authenticated cancellation-shock follow-up and its complete browser recording remain unverified.

| Gate | Verdict | Evidence |
| --- | --- | --- |
| SHAP explanation | PASS | An authenticated browser received a Vertex-planned, model_shap-backed answer in 3.707 s. Lead time ranked first at 0.4965 mean absolute SHAP in model-output units, citing mlflow:hotel-decision-models/1. The answer recommends checking lead time when reviewing scores and explains the limits of attribution. The artifact gives 0.4964797906486075. |
| Cancellation-shock context and recommendation | FAIL | The fresh conference prerequisite ended at planning with model_unavailable and no MCP calls. There was no authenticated strategy in that session to follow up on. The registered model independently calculates EUR 200 nightly, 112 bookings and EUR 10,222.25 expected net room revenue in the shock scenario, versus EUR 13,872.89 at baseline. These are reference values for the live gate. |
| Recruiter materials | PASS for existing presentation | The architecture explorer presents distinct layers and parallel specialists. ML Insights shows the 7,106-observation holdout, comparison charts and model provenance. Recommended questions cover distinct workflows. The hosted recruiter and architecture videos are walkthroughs, and the managed evidence video is a replay. |
| Live recording coverage | FAIL | The authenticated SHAP recording is retained locally at data/local/product-video/managed-shap-live.webm. The cancellation-shock recording shows the prerequisite failure. Complete live recordings for all recommended questions remain unavailable. |
| Call budget and private access | PASS | Three Vertex calls were observed across the prerequisite and SHAP. The managed validation caps bounded each attempt, and one call remained. A new strategy and follow-up would require up to four calls. Invite redemption showed five investigations and anonymous investigation creation returned HTTP 401. No resources were provisioned or billing settings changed. |

The affected Vertex and investigation tests passed. Prior local PostgreSQL recovery, approval and rollback evidence remains applicable. Invoiced costs were unavailable.

Trusted HTTPS and API health passed after restoring the serving configuration. The guest confirmed automatic poweroff at 9:54:14 PM Pacific on December 3, 2026. A fresh five-investigation invite was delivered separately to the operator in a private local terminal.

## Portfolio release decision

The owner accepted the remaining cancellation-shock limitation for private portfolio publication on December 3, 2026. The historical full managed acceptance verdict above remains FAIL. The independent artifact calculation verifies the scenario values; the managed follow-up and its recording remain unverified. The separate authenticated SHAP screen recording is included with the three existing walkthroughs.