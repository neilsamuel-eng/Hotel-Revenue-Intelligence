"use client";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, CirclePlay, LockKeyhole, Sparkles } from "lucide-react";
import { data, money, pct } from "@/lib/workbench";
import {
  readEvents,
  redeem,
  request,
  type AdvisorResult,
} from "@/lib/advisor-api";
import { Button, Card } from "./ui";
import { questions } from "@/lib/recommended-questions";

const steps: Record<string, string> = {
  plan: "Review the question",
  dispatch: "Choose evidence sources",
  analytics: "Review hotel performance",
  model: "Estimate demand and cancellations",
  policy: "Check hotel policies",
  assess: "Confirm evidence coverage",
  optimization: "Compare pricing and limits",
  critic: "Validate risk and policy",
  approval: "Await approval",
};
const suggestions = questions;
const states: Record<string, string> = {
  approval_required: "Ready for approval",
  applied: "Simulation applied",
  declined: "Simulation declined",
  rolled_back: "Simulation rolled back",
  insufficient_evidence: "There is insufficient evidence for this question.",
  clarification_needed: "Please specify one stay date for this forecast or strategy.",
  tool_failure: "A required data source was unavailable.",
  unsafe_request: "This request cannot be processed.",
  answered: "Answer ready",
  model_response_unavailable: "A supported answer could not be generated.",
  model_unavailable: "The live model is temporarily unavailable.",
};

export function Advisor() {
  const [mode, setMode] = useState<"replay" | "live">("replay");
  const [token, setToken] = useState("");
  const [question, setQuestion] = useState("Optimize the conference weekend booking limit");
  const [csrf, setCsrf] = useState("");
  const [canApprove, setCanApprove] = useState(false);
  const [remaining, setRemaining] = useState<number>();
  const [execution, setExecution] = useState<{stage: string; elapsed: number; tools: string[]; specialists: string[]; replans: number}[]>([]);
  const [run, setRun] = useState("");
  const [history, setHistory] = useState<string[]>([]);
  const [result, setResult] = useState<AdvisorResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const active = useRef<AbortController | null>(null);
  const replayTimer = useRef<ReturnType<typeof setInterval> | null>(null);
  useEffect(
    () => () => {
      active.current?.abort();
      if (replayTimer.current) clearInterval(replayTimer.current);
    },
    [],
  );
  function change(next: "replay" | "live") {
    active.current?.abort();
    if (replayTimer.current) clearInterval(replayTimer.current);
    setMode(next);
    setHistory([]);
    setExecution([]);
    setResult(null);
    setError("");
    setBusy(false);
  }
  function replay() {
    setHistory([]);
    setExecution([]);
    setResult(null);
    setBusy(true);
    let cursor = 0;
    replayTimer.current = setInterval(() => {
      const entry = data.replay[cursor++];
      if (!entry) {
        if (replayTimer.current) clearInterval(replayTimer.current);
        setBusy(false);
        return;
      }
      if (entry.event === "progress" && "stage" in entry.data)
        setHistory((previous) => [
          ...previous,
          steps[String(entry.data.stage)] ?? String(entry.data.stage),
        ]);
      if (entry.event === "result") setResult(entry.data as AdvisorResult);
      if (entry.event === "approval")
        setResult((previous) =>
          previous ? { ...previous, status: "applied" } : null,
        );
    }, 270);
  }
  async function ask(followUp = false) {
    const controller = new AbortController();
    active.current = controller;
    setBusy(true);
    setError("");
    setExecution([]);
    setResult(null);
    setHistory([]);
    setExecution([]);
    try {
      const next = await request<{ investigation_id: string; remaining_investigations?: number }>(
        "/investigations",
        {
          question,
          stay: followUp ? null : data.conference.arrival_date,
          follow_up: followUp ? run : null,
        },
        csrf,
      );
      setRun(next.investigation_id);
      setRemaining(next.remaining_investigations);
      await readEvents(
        next.investigation_id,
        controller.signal,
        (kind, payload) => {
          if (kind === "progress") {
            const strings = (value: unknown) => Array.isArray(value) ? value.filter((v): v is string => typeof v === "string") : [];
            setExecution((previous) => [...previous, {
              stage: String(payload.stage),
              elapsed: Number(payload.elapsed_ms ?? 0),
              tools: strings(payload.tools),
              specialists: strings(payload.specialists),
              replans: Number(payload.replans ?? 0),
            }]);
          }
          if (kind === "progress")
            setHistory((previous) => [
              ...previous,
              steps[String(payload.stage)] ?? String(payload.stage),
            ]);
          if (kind === "result") setResult(payload as AdvisorResult);
          if (kind === "error")
            setError("The investigation could not continue. Please try again.");
        },
      );
    } catch (failure) {
      if (!controller.signal.aborted) setError((failure as Error).message);
    } finally {
      if (active.current === controller) setBusy(false);
    }
  }
  async function decide(approved: boolean, rollback = false) {
    if (!result?.strategy_hash) return;
    setBusy(true);
    setError("");
    try {
      const updated = await request<AdvisorResult>(
        "/investigations/" + run + "/" + (rollback ? "rollback" : "approval"),
        { strategy_hash: result.strategy_hash, approved },
        csrf,
      );
      setResult((previous) => ({ ...previous, ...updated }));
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="page-heading">
        <h1>AI Revenue Advisor</h1>
        <p>Follow the evidence behind a hotel decision.</p>
      </div>
      <div className="tabs" aria-label="Advisor mode">
        <Button
          className="secondary"
          aria-pressed={mode === "replay"}
          onClick={() => change("replay")}
        >
          <CirclePlay size={16} /> Recorded replay
        </Button>
        <Button
          className="secondary"
          aria-pressed={mode === "live"}
          onClick={() => change("live")}
        >
          <LockKeyhole size={16} /> Live invite
        </Button>
      </div>
      <div className="dashboard-grid advisor-grid">
        <Card>
          <div className="card-head">
            <div>
              <h2>
                {mode === "replay"
                  ? "Conference weekend investigation"
                  : "Start an investigation"}
              </h2>
              <p>
                {mode === "replay"
                  ? "Recorded local execution · no live calls"
                  : "Invite-only · scoped access and simulated updates"}
              </p>
            </div>
            <Sparkles size={22} />
          </div>
          {mode === "replay" ? (
            <>
              <p>
                Watch the advisor compare demand, cancellation risk and booking
                limits, then replay a simulated approval.
              </p>
              <Button disabled={busy} onClick={replay}>
                <CirclePlay size={16} /> Play guided replay
              </Button>
            </>
          ) : csrf ? (
            <>
              {remaining !== undefined && <p aria-live="polite"><strong>{remaining} of 5 investigations remaining</strong> · Shared usage limits apply.</p>}
              <div className="suggestions">
                {suggestions.map((item) => (
                  <Button
                    key={item.category}
                    className="secondary compact"
                    onClick={() => setQuestion(item.text)}
                  >
                    {item.category}
                  </Button>
                ))}
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void ask();
                }}
              >
                <label className="field">
                  Ask a hotel revenue question
                  <textarea
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    minLength={4}
                    maxLength={500}
                    required
                  />
                </label>
                <div className="tabs">
                  <Button type="submit" disabled={busy || remaining === 0}>
                    Investigate <ArrowRight size={16} />
                  </Button>
                  {run && (
                    <Button
                      className="secondary"
                      type="button"
                      disabled={busy || remaining === 0}
                      onClick={() => void ask(true)}
                    >
                      Ask as follow-up
                    </Button>
                  )}
                  {busy && (
                    <Button
                      className="secondary"
                      type="button"
                      onClick={() => active.current?.abort()}
                    >
                      Stop viewing
                    </Button>
                  )}
                </div>
              </form>
            </>
          ) : (
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setBusy(true);
                setError("");
                try {
                  const session = await redeem(token.trim());
                  setCsrf(session.csrf_token);
                  setCanApprove(session.can_approve);
                  setRemaining(session.remaining_investigations);
                  setToken("");
                } catch (failure) {
                  setError((failure as Error).message);
                } finally {
                  setBusy(false);
                }
              }}
            >
              <label className="field">
                Invitation token
                <input
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  type="password"
                  autoComplete="off"
                  required
                  minLength={40}
                  maxLength={100}
                />
              </label>
              <Button disabled={busy} type="submit">
                Open live advisor
              </Button>
            </form>
          )}
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
        </Card>
        <Card>
          <h2>Investigation activity</h2>
          <div aria-live="polite">
            <ol className="activity">
              {history.map((step, i) => (
                <li key={i}>{step}</li>
              ))}
            </ol>
            {!history.length && <p>Activity appears as each step completes.</p>}
          </div>
        </Card>
      </div>
      {!!execution.length && <Card><h2>Live execution map</h2><ol className="architecture-flow">{execution.map((event, index) => <li key={index}><div className="architecture-layer layer-1"><div><strong>{steps[event.stage] ?? event.stage}</strong><p>{(event.elapsed / 1000).toFixed(2)} s elapsed{event.replans ? " · Replanned once" : ""}</p>{!!event.specialists.length && <p>Selected specialists · {event.specialists.join(", ")}</p>}{!!event.tools.length && <p>Tools · {event.tools.join(", ")}</p>}</div></div></li>)}</ol>{!!result?.summary_sources?.length && <p>Evidence · {result.summary_sources.join(", ")}</p>}</Card>}
      {result && (
        <Card aria-live="polite">
          <h2>{result.status === "answered" && result.kind === "policy" ? "Policy answer" : states[result.status] ?? result.status}</h2>
          {result.summary && <p>{result.summary}</p>}
          {result.channel_revenue && (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-sm">
                <caption className="mb-2 text-left">
                  {result.channel_revenue.start} to {result.channel_revenue.end} · {result.channel_revenue.basis}
                </caption>
                <thead><tr><th scope="col">Rank</th><th scope="col">Channel</th><th scope="col">Bookings</th><th scope="col">Room revenue (EUR)</th></tr></thead>
                <tbody>{result.channel_revenue.rows.map((row, i) => (
                  <tr key={row.channel}><td>{i + 1}</td><th scope="row">{row.channel}</th><td>{row.bookings}</td><td>{money(row.revenue, 2)}</td></tr>
                ))}</tbody>
              </table>
            </div>
          )}
          {!!result.summary_sources?.length && <p className="mt-2 text-xs">Sources {result.summary_sources.join(", ")}</p>}
          {mode === "live" &&
            ["answered", "approval_required", "applied"].includes(
              result.status,
            ) && (
              <p>
                {result.planning === "vertex"
                  ? "Planning: Vertex AI"
                  : "Planning: local deterministic workflow"}
              </p>
            )}
          {result.strategy && (
            <div className="compare">
              <div>
                <span>Recommended nightly rate</span>
                <strong>
                  {money(result.strategy.optimized.strategy.price)}
                </strong>
                <p>
                  Booking limit{" "}
                  {result.strategy.optimized.strategy.booking_limit} ·
                  displacement risk{" "}
                  {pct(result.strategy.optimized.displacement_probability)}
                </p>
              </div>
              <div>
                <span>Expected net room revenue</span>
                <strong>
                  {money(result.strategy.optimized.expected_net_revenue)}
                </strong>
                <p>
                  Baseline{" "}
                  {money(result.strategy.baseline.expected_net_revenue)}
                </p>
              </div>
            </div>
          )}
          {result.citations?.policy?.map((cite) => (
            <blockquote key={cite.source + cite.quote}>
              <strong>{cite.section}</strong>
              <p>{cite.quote}</p>
              <cite>
                {cite.source} · effective {cite.effective}
              </cite>
            </blockquote>
          ))}
          {result.citations?.forecast && (
            <p>Model evidence: {result.citations.forecast}</p>
          )}
          {mode === "live" &&
            canApprove &&
            result.status === "approval_required" && (
              <div className="tabs">
                <Button disabled={busy} onClick={() => void decide(true)}>
                  Approve simulated update
                </Button>
                <Button
                  className="secondary"
                  disabled={busy}
                  onClick={() => void decide(false)}
                >
                  Decline
                </Button>
              </div>
            )}
          {mode === "live" && canApprove && result.status === "applied" && (
            <Button
              className="secondary"
              disabled={busy}
              onClick={() => void decide(true, true)}
            >
              Rollback simulated update
            </Button>
          )}
        </Card>
      )}
    </>
  );
}
