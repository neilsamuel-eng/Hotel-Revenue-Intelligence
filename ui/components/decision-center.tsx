"use client";
import { useState } from "react";
import { ArrowRight, CircleCheck, ShieldCheck } from "lucide-react";
import { data, money, pct, simplifiedNet } from "@/lib/workbench";
import { Button, Card } from "./ui";

const scenarios = {
  conference: "Conference weekend",
  cancellation_shock: "Cancellation shock",
  competitor_rate: "Competitor price",
};
export function DecisionCenter() {
  const [scenario, setScenario] =
    useState<keyof typeof scenarios>("conference");
  const [price, setPrice] = useState(data.constraints.reference_rate);
  const [limit, setLimit] = useState(data.constraints.capacity);
  const recorded = data.conference.scenarios[scenario];
  const trial = simplifiedNet(price, limit);
  return (
    <>
      <div className="page-heading">
        <h1>Decision center</h1>
        <p>Compare tested scenarios or explore a simplified estimate.</p>
      </div>
      <Card>
        <div className="card-head">
          <div>
            <h2>Scenario comparison</h2>
            <p>Recorded model simulations · City Hotel · September 1, 2017</p>
          </div>
          <ShieldCheck size={21} />
        </div>
        <div className="tabs" aria-label="Scenarios">
          {Object.entries(scenarios).map(([key, label]) => (
            <Button
              key={key}
              className="secondary"
              aria-pressed={scenario === key}
              onClick={() => setScenario(key as keyof typeof scenarios)}
            >
              {label}
            </Button>
          ))}
        </div>
        <div className="compare">
          {[
            ["Baseline", recorded.baseline],
            ["Recommended", recorded.optimized],
          ].map(([label, outcome]) => {
            const x = outcome as typeof recorded.baseline;
            return (
              <div key={String(label)}>
                <span>{String(label)}</span>
                <strong>{money(x.expected_net_revenue)}</strong>
                <p>Expected net room revenue</p>
                <dl>
                  <dt>Nightly rate</dt>
                  <dd>{money(x.strategy.price)}</dd>
                  <dt>Booking limit</dt>
                  <dd>{x.strategy.booking_limit}</dd>
                  <dt>Displacement risk</dt>
                  <dd>{pct(x.displacement_probability)}</dd>
                  <dt>Simulated interval</dt>
                  <dd>
                    {money(x.revenue_p05)}–{money(x.revenue_p95)}
                  </dd>
                </dl>
              </div>
            );
          })}
        </div>
        <p className="callout">
          <CircleCheck size={16} /> Existing reservation rates are held fixed in
          the recorded strategies.
        </p>
      </Card>
      <Card>
        <h2>Simplified browser simulator</h2>
        <p>
          Price-sensitive demand with commission and relocation costs. The
          estimate assumes accepted bookings arrive and does not predict
          displacement probability.
        </p>
        <div className="simulator">
          <label>
            Nightly rate <strong>{money(price)}</strong>
            <input
              type="range"
              min={data.constraints.min_rate}
              max={data.constraints.max_rate}
              value={price}
              onChange={(e) => setPrice(+e.target.value)}
            />
          </label>
          <label>
            Booking limit <strong>{limit}</strong>
            <input
              type="range"
              min={data.constraints.capacity}
              max={
                data.constraints.capacity + data.constraints.max_extra_inventory
              }
              value={limit}
              onChange={(e) => setLimit(+e.target.value)}
            />
          </label>
          <div>
            <span>Illustrative net room revenue</span>
            <div className="large-stat" aria-live="polite">
              {money(trial.net)}
            </div>
          </div>
        </div>
      </Card>
      <Button asChild>
        <a href="/advisor/">
          Review the recorded advisor investigation <ArrowRight size={16} />
        </a>
      </Button>
    </>
  );
}
