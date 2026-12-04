"use client";

import { useState } from "react";
import { ArrowDown, Brain, Cloud, Database, GitBranch, LockKeyhole, Server, Workflow } from "lucide-react";
import { Card } from "./ui";

const maps = {
  "End to end": [["Spark · Delta · Kafka", "Historical bookings and simulated event replay feed the warehouse."], ["dbt · DuckDB · BigQuery", "dbt validates contracts. DuckDB serves advisor analytics; BigQuery was reconciled separately."], ["FastAPI · MCP · Vertex AI", "The advisor chooses specialist tools and streams evidence and answers."]],
  "Agent and MCP": [["LangGraph supervisor", "Vertex selects the route and tool needs using the authenticated hotel and scoped conversation."], ["Analytics · Model · Policy", "Selected specialists execute in parallel through private MCP sessions."], ["Critic · evidence", "One bounded replan can retry failed branches. The critic verifies a proposed strategy before the approval pause."]],
  "Knowledge retrieval": [["Docling · policy structure", "Synthetic policies become section and table-aware chunks with source metadata."], ["PostgreSQL · pgvector", "Scope to the hotel and effective date; combine lexical and vector evidence."], ["Cross-encoder · cited facts", "Rank eligible passages. The advisor selects supported facts or abstains."]],
  "Machine learning": [["Chronological features", "Fit using booking-time inputs and eligible labels only."], ["Optuna · LightGBM · Logistic", "Tune within training, calibrate later and measure the untouched holdout."], ["MLflow · Monte Carlo", "Version a checksum-verified model and compare bounded booking strategies."]],
  "Data engineering": [["Batch and replay", "Spark and Delta process the batch. Kafka replay persists the event-time watermark."], ["Checkpoint and warehouse", "Offsets, idempotency and dead letters control replay; dbt builds tested relations."], ["Airflow · export", "A local DAG orchestrates the batch. Public UI reads aggregates and a redacted replay."]],
  "Persistence and approval": [["Scoped request", "Invitation binds the actor and hotel; server-side quotas apply."], ["PostgreSQL checkpoints", "Investigation and explicit follow-up survive API restarts."], ["Exact approval · simulated rollback", "The validated strategy hash, actor, expiry and action bind each authorized write."]],
  "GCP security": [["IAP · keyless IAM", "Only HTTPS is public. IAP restricts SSH and scoped identity reaches Google APIs."], ["Caddy · internal network", "Private MCP and PostgreSQL have no public listener."], ["Existing single VM", "Vertex and bounded managed checks ran on the personal project. Multi-zone serving and public self-service are proposals."]],
} as const;

export function ArchitectureExplorer() {
  const [view, choose] = useState<keyof typeof maps>("End to end");
  const icons = [Database, Workflow, Server];
  return <Card><h2>Architecture explorer</h2><p>Trace the deployed system from ingestion to an approved decision.</p><div className="tabs" aria-label="Architecture views">{Object.keys(maps).map(key => <button className="secondary compact" key={key} aria-pressed={view === key} onClick={() => choose(key as keyof typeof maps)}>{key}</button>)}</div>
  <ol className="architecture-flow">{maps[view].map(([name, text], i) => {const Icon = view === "GCP security" ? [LockKeyhole, Server, Cloud][i] : view === "Agent and MCP" ? [Brain, GitBranch, Workflow][i] : icons[i];return <li key={name}><div className={"architecture-layer layer-" + i}><Icon aria-hidden="true" /><div><strong>{name}</strong><p>{text}</p>{view === "Agent and MCP" && i === 1 && <div className="architecture-branches"><span>Analytics</span><span>Models</span><span>Knowledge</span></div>}</div></div>{i < 2 && <ArrowDown aria-hidden="true" />}</li>;})}</ol></Card>;
}