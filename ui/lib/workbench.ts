import snapshot from "@/data/workbench.json";

export const views = [
  "overview",
  "demand",
  "pricing",
  "decisions",
  "advisor",
  "models",
  "evidence",
] as const;
export type View = (typeof views)[number];
export const data = snapshot;
export const months = [...new Set(data.daily.map((row) => row.day.slice(0, 7)))]
  .sort()
  .reverse();
export const money = (n: number, digits = 0) =>
  new Intl.NumberFormat("en-IE", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: digits,
  }).format(n);
export const num = (n: number) => new Intl.NumberFormat("en-IE").format(n);
export const pct = (n: number) =>
  new Intl.NumberFormat("en-IE", {
    style: "percent",
    maximumFractionDigits: 1,
  }).format(n);
export const monthLabel = (value: string) =>
  new Intl.DateTimeFormat("en", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(value + "-01T00:00:00Z"));

export function summarize(rows: typeof data.daily) {
  const total = rows.reduce(
    (a, r) => ({
      gross: a.gross + r.gross,
      net: a.net + r.net,
      nights: a.nights + r.nights,
      rooms: a.rooms + r.capacity,
    }),
    { gross: 0, net: 0, nights: 0, rooms: 0 },
  );
  return {
    ...total,
    adr: total.nights ? total.gross / total.nights : 0,
    revpar: total.rooms > 0 && rows.every((r) => r.capacity > 0 && r.nights <= r.capacity) ? total.gross / total.rooms : null,
    occupancy: total.rooms ? total.nights / total.rooms : 0,
  };
}
export function riskBands(hotel: string, month: string) {
  return data.risk
    .filter((r) => r.hotel_id === hotel && r.month === month)
    .sort((a, b) => parseInt(a.band) - parseInt(b.band))
    .map((r) => ({ ...r, percent: (100 * r.canceled) / r.bookings }));
}
export function simplifiedNet(price: number, limit: number) {
  const c = data.constraints;
  const modeledDemand =
    data.conference.demand_proxy *
    Math.pow(price / c.reference_rate, -c.elasticity);
  const accepted = Math.min(limit, modeledDemand);
  const arrivals = accepted;
  const occupied = Math.min(c.capacity, arrivals);
  return {
    accepted,
    net:
      occupied * price * (1 - c.commission) -
      Math.max(0, arrivals - c.capacity) * c.relocation_cost,
  };
}
