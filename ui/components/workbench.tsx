"use client";

import {
  ArrowDownToLine,
  ArrowRight,
  BedDouble,
  CalendarDays,
  ChartNoAxesCombined,
  CircleHelp,
  ClipboardCheck,
  LayoutDashboard,
  Menu,
  Percent,
  Sparkles,
  WalletCards,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  data,
  months,
  monthLabel,
  money,
  num,
  pct,
  riskBands,
  summarize,
  type View,
} from "@/lib/workbench";
import { Card, Button, cn } from "./ui";
import { PaceChart, RevenueChart } from "./charts";
import { DecisionCenter } from "./decision-center";
import { Advisor } from "./advisor";
import { ModelInsights } from "./model-insights";
import { ArchitectureExplorer } from "./architecture-explorer";

const nav = [
  ["overview", "Overview", LayoutDashboard],
  ["demand", "Demand & Risk", ChartNoAxesCombined],
  ["pricing", "Pricing Calendar", CalendarDays],
  ["decisions", "Decision Center", ClipboardCheck],
  ["advisor", "Revenue Advisor", Sparkles],
  ["models", "ML Insights", ChartNoAxesCombined],
] as const;
const route = (view: string) => (view === "overview" ? "/" : "/" + view + "/");
const titles: Record<View, string> = {
  overview: "Revenue overview",
  demand: "Demand & risk",
  pricing: "Pricing calendar",
  decisions: "Decision center",
  advisor: "AI Revenue Advisor",
  models: "Machine Learning Insights",
  evidence: "Technical evidence",
};

export function Workbench({ view }: { view: View }) {
  const [hotel, setHotel] = useState(data.conference_hotel);
  const [month, setMonth] = useState(months[0]);
  const [menu, setMenu] = useState(false);
  const [selectedDay, setSelectedDay] = useState<string | null>(null);
  useEffect(() => {
    const savedHotel = sessionStorage.getItem("stayline.hotel");
    const savedMonth = sessionStorage.getItem("stayline.month");
    if (savedHotel && data.hotels.some((item) => item.id === savedHotel))
      setHotel(savedHotel);
    if (savedMonth && months.includes(savedMonth)) setMonth(savedMonth);
  }, []);
  const name = data.hotels.find((x) => x.id === hotel)?.name ?? hotel;
  const rows = data.daily.filter(
    (x) => x.hotel_id === hotel && x.day.startsWith(month),
  );
  const totals = summarize(rows);
  const risk = riskBands(hotel, month);
  const day = rows.find((x) => x.day === selectedDay);
  const peak = Math.max(1, ...rows.map((x) => x.gross / x.nights));
  const risks = (
    <div className="risk-list">
      {risk.map((x) => (
        <div key={x.band} className="risk-row">
          <div>
            <span>{x.band}</span>
            <strong>{pct(x.canceled / x.bookings)}</strong>
          </div>
          <progress
            aria-label={x.band + " cancellation rate"}
            value={x.percent}
            max={100}
          />
        </div>
      ))}
    </div>
  );
  function exportCsv() {
    const file = new Blob(
      [
        "date,room_nights,room_revenue_eur\n" +
          rows
            .map((r) => [r.day, r.nights, r.gross.toFixed(2)].join(","))
            .join("\n"),
      ],
      { type: "text/csv" },
    );
    const link = document.createElement("a");
    const url = URL.createObjectURL(file);
    link.href = url;
    link.download = hotel + "-" + month + ".csv";
    link.click();
    URL.revokeObjectURL(url);
  }
  return (
    <div className="shell">
      <a href="#main" className="skip">
        Skip to content
      </a>
      <aside className={cn("sidebar", menu && "open")}>
        <a href="/" className="brand" aria-label="Stayline overview">
          <span className="brand-mark">
            <ChartNoAxesCombined size={23} />
          </span>
          <span>
            Stayline<small>Revenue intelligence</small>
          </span>
        </a>
        <nav aria-label="Workbench" className="nav">
          {nav.map(([id, label, Icon]) => (
            <a
              key={id}
              href={route(id)}
              className={cn("nav-item", view === id && "current")}
              aria-current={view === id ? "page" : undefined}
            >
              <Icon size={17} />
              {label}
            </a>
          ))}
        </nav>
        <div className="sidebar-footer">
          <a
            href="/evidence/"
            className={cn("nav-item", view === "evidence" && "current")}
          >
            <CircleHelp size={17} />
            Technical evidence
          </a>
          <span className="sidebar-note">
            <i /> Public demo workspace
          </span>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <div className="top-title">
            <Button
              aria-label="Toggle navigation"
              aria-expanded={menu}
              className="menu"
              onClick={() => setMenu(!menu)}
            >
              <Menu size={20} />
            </Button>
            <span>{titles[view]}</span>
          </div>
          {(["overview", "demand", "pricing"] as View[]).includes(view) && (
            <div className="filters">
              <label>
                <BedDouble size={16} />
                <select
                  aria-label="Hotel"
                  value={hotel}
                  onChange={(e) => {
                    setHotel(e.target.value);
                    sessionStorage.setItem("stayline.hotel", e.target.value);
                    setSelectedDay(null);
                  }}
                >
                  {data.hotels.map((h) => (
                    <option key={h.id} value={h.id}>
                      {h.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <CalendarDays size={16} />
                <select
                  aria-label="Reporting month"
                  value={month}
                  onChange={(e) => {
                    setMonth(e.target.value);
                    sessionStorage.setItem("stayline.month", e.target.value);
                    setSelectedDay(null);
                  }}
                >
                  {months.map((m) => (
                    <option key={m} value={m}>
                      {monthLabel(m)}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}
        </header>
        <main id="main" className="main">
          {view === "overview" && (
            <>
              <section className="hero">
                <div className="hero-text">
                  <span className="hero-label">
                    <i /> Hotel performance
                  </span>
                  <h1>Revenue overview</h1>
                  <p>See what’s driving room revenue and where to act next.</p>
                  <Button asChild className="hero-button">
                    <a href="/decisions/">
                      Open decision center <ArrowRight size={16} />
                    </a>
                  </Button>
                </div>
              </section>
              <div className="metrics">
                <Metric
                  title="Room revenue"
                  value={money(totals.gross)}
                  Icon={WalletCards}
                  detail="Observed room charges"
                />
                <Metric
                  title="Average daily rate"
                  value={money(totals.adr, 2)}
                  Icon={ChartNoAxesCombined}
                  detail="Per occupied room night"
                />
                <Metric
                  title="Room nights"
                  value={num(totals.nights)}
                  Icon={BedDouble}
                  detail="Occupied room nights"
                />
                <Metric
                  title="Modeled RevPAR"
                  value={totals.revpar === null ? "Unavailable" : money(totals.revpar, 2)}
                  Icon={Percent}
                  detail={totals.revpar === null ? "Occupied nights exceed assumed capacity" : "Uses synthetic room capacity"}
                />
              </div>
              <div className="dashboard-grid">
                <Card>
                  <div className="card-head">
                    <div>
                      <h2>Daily room revenue</h2>
                      <p>
                        {name} · {monthLabel(month)}
                      </p>
                    </div>
                    <Button className="secondary compact" onClick={exportCsv}>
                      <ArrowDownToLine size={15} /> Export CSV
                    </Button>
                  </div>
                  <RevenueChart rows={rows} />
                </Card>
                <Card>
                  <div className="card-head">
                    <div>
                      <h2>Cancellation risk</h2>
                      <p>Observed by booking lead time</p>
                    </div>
                  </div>
                  {risks}
                  <a className="text-link" href="/demand/">
                    Explore demand & risk <ArrowRight size={15} />
                  </a>
                </Card>
              </div>
              <Card className="inline-card">
                <div>
                  <h2>Conference weekend</h2>
                  <p>
                    Compare a simulated price and booking limit for the City
                    Hotel scenario.
                  </p>
                </div>
                <Button asChild className="secondary">
                  <a href="/decisions/">
                    Compare strategies <ArrowRight size={15} />
                  </a>
                </Button>
              </Card>
            </>
          )}
          {view === "demand" && (
            <>
              <Heading
                title="Demand & reservation risk"
                description={
                  name + " · historical demand signals and a scoped forecast"
                }
              />
              <div className="dashboard-grid">
                <Card>
                  <h2>Booking pace</h2>
                  <p>Observed arrivals by month and booking lead time.</p>
                  <PaceChart
                    rows={data.pace.filter((x) => x.hotel_id === hotel)}
                  />
                </Card>
                <Card>
                  <h2>Cancellation risk</h2>
                  <p>{monthLabel(month)} · observed cohorts</p>
                  {risks}
                </Card>
              </div>
              <Card>
                <h2>Conference arrival forecast</h2>
                {hotel === data.conference_hotel ? (
                  <>
                    <p>
                      Scoped one-day forecast for{" "}
                      {data.forecast.scenario_forecast.arrival_date}.
                    </p>
                    <div className="large-stat">
                      {num(
                        Math.round(data.forecast.scenario_forecast.bookings),
                      )}{" "}
                      <small>bookings</small>
                    </div>
                    <p>
                      Held-out forecast error ·{" "}
                      {pct(data.forecast.hist_gradient.wape)} weighted absolute
                      error for the tree model.
                    </p>
                  </>
                ) : (
                  <p>A trained forecast is unavailable for this hotel.</p>
                )}
              </Card>
            </>
          )}
          {view === "pricing" && (
            <>
              <Heading
                title="Pricing calendar"
                description={
                  name + " · observed average room rate by stay date"
                }
              />
              <div className="dashboard-grid">
                <Card>
                  <h2>{monthLabel(month)}</h2>
                  <p>Select a day to inspect its room rate and revenue.</p>
                  <div className="calendar">
                    {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map(
                      (label) => (
                        <span className="weekday" key={label}>
                          {label}
                        </span>
                      ),
                    )}
                    {Array.from(
                      {
                        length:
                          (new Date(month + "-01T00:00:00Z").getUTCDay() + 6) %
                          7,
                      },
                      (_, index) => (
                        <span key={"space" + index} aria-hidden="true" />
                      ),
                    )}
                    {rows.map((row) => (
                      <button
                        type="button"
                        aria-pressed={selectedDay === row.day}
                        key={row.day}
                        onClick={() => setSelectedDay(row.day)}
                        style={{
                          backgroundColor:
                            "rgba(3,140,113," +
                            (0.07 + (0.23 * (row.gross / row.nights)) / peak) +
                            ")",
                        }}
                      >
                        <span>{row.day.slice(-2)}</span>
                        <strong>{money(row.gross / row.nights)}</strong>
                      </button>
                    ))}
                  </div>
                </Card>
                <Card>
                  <h2>{day ? day.day : "Daily detail"}</h2>
                  {day ? (
                    <>
                      <p>{num(day.nights)} occupied nights</p>
                      <div className="large-stat">{money(day.gross)}</div>
                      <p>
                        Room revenue · {money(day.gross / day.nights, 2)}{" "}
                        average room rate
                      </p>
                    </>
                  ) : (
                    <p>Select a day on the calendar.</p>
                  )}
                  <hr />
                  <h2>Market scenario</h2>
                  <p>
                    Synthetic City Hotel competitor reference for the conference
                    weekend.
                  </p>
                  <div className="large-stat">
                    {money(data.constraints.competitor_rate)}
                  </div>
                </Card>
              </div>
            </>
          )}
          {view === "decisions" && <DecisionCenter />}
          {view === "advisor" && <Advisor />}
          {view === "models" && <ModelInsights />}
          {view === "evidence" && <ArchitectureExplorer />}
          {view === "evidence" && (
            <Card>
              <h2>Product walkthroughs</h2>
              <p>Recorded screen walkthroughs. The product tour shows the public demo and its guided replay.</p>
              <div className="product-grid two">
                <div><h3>Recruiter walkthrough</h3><video controls preload="none" width="100%" aria-label="Recruiter walkthrough" src="/walkthroughs/recruiter.webm" /></div>
                <div><h3>Technical architecture</h3><video controls preload="none" width="100%" aria-label="Technical architecture walkthrough" src="/walkthroughs/architecture.webm" /></div><div><h3>Managed answer evidence replay</h3><p>Actual managed answers and the incomplete follow-up check.</p><video controls preload="none" width="100%" aria-label="Managed answer evidence replay" src="/walkthroughs/managed-evidence.webm" /></div>
              </div>
            </Card>
          )}
          {view === "evidence" && (
            <>
              <Heading
                title="Technical evidence"
                description="Data provenance, measured validation and recorded workflow."
              />
              <Card>
                <h2>Data and model</h2>
                <p>
                  Hotel Booking Demand, two Portuguese properties, 2015–2017.
                  Workbench charts use aggregate warehouse outputs. Synthetic
                  inventory and pricing assumptions are identified in the
                  business views.
                </p>
                <ul>
                  <li>
                    Cancellation model holdout ROC-AUC:{" "}
                    {data.cancellation_model.roc_auc.toFixed(3)}
                  </li>
                  <li>
                    MCP tools verified:{" "}
                    {data.evaluation.protocol.discovered_tools.length}
                  </li>
                  <li>
                    Recorded local conference request:{" "}
                    {data.evaluation.conference_cold_seconds.toFixed(2)} seconds
                  </li>
                </ul>
              </Card>
              <Card>
                <h2>Workflow evidence</h2>
                <ol>
                  {data.replay
                    .filter((e) => e.event === "progress")
                    .map((e, i) => (
                      <li key={i}>{"stage" in e.data ? e.data.stage : ""}</li>
                    ))}
                </ol>
              </Card>
            </>
          )}
        </main>
      </div>
    </div>
  );
}
function Metric({
  title,
  value,
  detail,
  Icon,
}: {
  title: string;
  value: string;
  detail: string;
  Icon: typeof BedDouble;
}) {
  return (
    <Card className="metric">
      <div>
        <span>{title}</span>
        <Icon size={17} />
      </div>
      <strong>{value}</strong>
      <small>{detail}</small>
    </Card>
  );
}
function Heading({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="page-heading">
      <h1>{title}</h1>
      <p>{description}</p>
    </div>
  );
}
