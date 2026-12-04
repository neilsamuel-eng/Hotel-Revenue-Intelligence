"use client";

import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import model from "@/data/model-insights.json";
import { data, money, num, pct } from "@/lib/workbench";
import { Card } from "./ui";

const charts = {
  roc: { title: "ROC curve", x: "False-positive rate", y: "True-positive rate" },
  pr: { title: "Precision–recall", x: "Recall", y: "Precision" },
  calibration: { title: "Calibration", x: "Predicted risk", y: "Observed cancellation rate" },
} as const;
type Chart = keyof typeof charts;

export function ModelInsights() {
  const [chart, setChart] = useState<Chart>("roc");
  const [hotel, setHotel] = useState(data.conference_hotel);
  const [days, setDays] = useState(30);
  const [nights, setNights] = useState(3);
  const example = model.profiles.find(p => p.hotel === hotel && p.days === days && p.nights === nights);
  const selected = charts[chart];
  const trees = model.models["Calibrated LightGBM"].confusion;
  const baseline = model.models["Logistic regression"].confusion;
  return (
    <section aria-labelledby="model-title" className="product-stack">
      <Card className="product-hero"><h1 id="model-title">Machine Learning Insights</h1><p>See how Stayline estimates cancellation risk and turns a demand forecast into a booking decision.</p></Card>
      <div className="product-grid">
        {["Training", "Calibration", "Holdout"].map((stage, i) => <Card key={stage}><h2>{stage}</h2><strong>{num(model.splits[i])}</strong><p>{["Fit preprocessing and models on eligible earlier bookings.", "Calibrate LightGBM probabilities on a later cohort.", "Compare predictions on the untouched latest cohort."][i]}</p></Card>)}
      </div>
      <Card><h2>Benchmark and feature inputs</h2><p>Hotel, lead time, stay length, party size and arrival month are known at booking time. Later reservation outcomes are excluded from the inputs.</p>
        <div className="product-table"><table><caption>Chronological holdout. Higher ROC AUC and average precision are better; lower Brier score is better.</caption><thead><tr><th scope="col">Model</th><th scope="col">ROC AUC</th><th scope="col">Average precision</th><th scope="col">Brier</th></tr></thead><tbody>{Object.entries(model.models).map(([name, v]) => <tr key={name}><th scope="row">{name}</th><td>{v.metrics.roc_auc.toFixed(3)}</td><td>{v.metrics.pr_auc.toFixed(3)}</td><td>{v.metrics.brier.toFixed(3)}</td></tr>)}</tbody></table></div>
        <p>LightGBM ranked cancellations better on this holdout. A high risk score supports review. It is a probability estimate, with uncertainty for any individual booking.</p>
      </Card>
      <Card><h2>{selected.title}</h2><div className="tabs" aria-label="Select model diagnostic">{(Object.keys(charts) as Chart[]).map(key => <button key={key} className="secondary compact" aria-pressed={chart === key} onClick={() => setChart(key)}>{charts[key].title}</button>)}</div><p>{selected.x} on the horizontal axis · {selected.y} on the vertical axis. Blue shows Logistic Regression; teal shows LightGBM.</p>
      <div role="region" aria-label={selected.title + " chart"} className="diagnostic-chart"><ResponsiveContainer width="100%" height={270}><LineChart margin={{ left: 2, right: 18, top: 14, bottom: 4 }}><CartesianGrid strokeDasharray="3 3" /><XAxis type="number" dataKey="x" domain={[0,1]} tickFormatter={pct} /><YAxis type="number" domain={[0,1]} tickFormatter={pct} /><Tooltip formatter={(n) => typeof n === "number" ? pct(n) : n} />{Object.entries(model.models).map(([name, values],i) => <Line key={name} name={name} data={values[chart]} dataKey="y" stroke={i ? "#087b6e" : "#3854a3"} strokeWidth={2} dot={false} isAnimationActive={false} />)}</LineChart></ResponsiveContainer></div></Card>
      <div className="product-grid two">
      <Card><h2>Confusion matrix</h2><div className="product-table"><table><caption>Holdout counts at a 50% score threshold</caption><thead><tr><th scope="col">Outcome</th><th scope="col">Logistic</th><th scope="col">LightGBM</th></tr></thead><tbody>{["Correct stay", "Stay flagged as cancellation", "Missed cancellation", "Correct cancellation"].map((label,i) => <tr key={label}><th scope="row">{label}</th><td>{num(baseline.flat()[i])}</td><td>{num(trees.flat()[i])}</td></tr>)}</tbody></table></div></Card>
        <Card><h2>What influenced model scores?</h2><p>Mean absolute SHAP attribution on the evaluated holdout sample. These values describe the fitted model.</p>{Object.entries(model.shap).sort((a,b)=>b[1]-a[1]).map(([name,value]) => <div key={name} className="importance"><span>{name.replace(/^(numbers|hotel)__/, "").replaceAll("_"," ")}</span><meter min={0} max={Math.max(...Object.values(model.shap))} value={value} aria-label={name} /><small>{value.toFixed(3)}</small></div>)}</Card>
      </div>
      <Card><h2>Try a cancellation prediction</h2><p>These examples were scored by registered model version {model.registered.version}. Each represents two adults, no children, and a September arrival.</p><div className="product-grid"><label className="field">Hotel<select value={hotel} onChange={e => setHotel(e.target.value)}>{data.hotels.map(h => <option key={h.id} value={h.id}>{h.name}</option>)}</select></label><label className="field">Lead time<select value={days} onChange={e => setDays(Number(e.target.value))}>{[3,14,30,60,120].map(d => <option key={d}>{d}</option>)}</select></label><label className="field">Nights<select value={nights} onChange={e => setNights(Number(e.target.value))}>{[1,3,7].map(n => <option key={n}>{n}</option>)}</select></label></div><p aria-live="polite"><strong>{example ? pct(example.risk) : "Unavailable"}</strong> estimated cancellation risk</p></Card>
      <Card><h2>From forecast to booking limits</h2><p>The tree forecast projected {model.forecast.scenario_forecast.bookings.toFixed(1)} bookings for {model.forecast.scenario_forecast.arrival_date}. On {model.forecast.holdout_days} holdout days, seasonal-naive WAPE was {pct(model.forecast.seasonal_naive.wape)} and tree WAPE was {pct(model.forecast.hist_gradient.wape)}.</p><p>Seeded Monte Carlo compares the outcomes of bounded price and inventory choices. The conference model estimated {money(data.conference.scenarios.conference.optimized.expected_net_revenue)} in net room revenue under the optimized strategy. <a href="/decisions/">Compare simulated strategies</a>.</p><p>MLflow registry: <code>{model.registered.name}/{model.registered.version}</code></p></Card>
    </section>
  );
}