"use client";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { money, num, type data } from "@/lib/workbench";

export function RevenueChart({ rows }: { rows: typeof data.daily }) {
  return (
    <div
      className="chart"
      role="img"
      aria-label="Daily room revenue area chart"
    >
      <ResponsiveContainer width="100%" height={238} minWidth={0}>
        <AreaChart
          data={rows}
          margin={{ top: 10, right: 12, left: 0, bottom: 3 }}
        >
          <defs>
            <linearGradient id="revenue-fill" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="#0cb99e" stopOpacity=".27" />
              <stop offset="100%" stopColor="#0cb99e" stopOpacity=".02" />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="#e8edf2" vertical={false} />
          <XAxis
            dataKey="day"
            tickFormatter={(d) => d.slice(-2)}
            tickLine={false}
            axisLine={false}
            minTickGap={24}
            tick={{ fill: "#4b6076", fontSize: 11 }}
          />
          <YAxis
            tickFormatter={(v) => "€" + Math.round(v / 1000) + "k"}
            width={55}
            tickLine={false}
            axisLine={false}
            tick={{ fill: "#4b6076", fontSize: 11 }}
          />
          <Tooltip
            formatter={(value) => [money(Number(value)), "Room revenue"]}
            labelFormatter={(d) => String(d)}
          />
          <Area
            type="monotone"
            dataKey="gross"
            stroke="#008f76"
            fill="url(#revenue-fill)"
            strokeWidth={2.5}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
export function PaceChart({ rows }: { rows: typeof data.pace }) {
  return (
    <div
      className="chart"
      role="img"
      aria-label="Monthly bookings and bookings made at least 30 days ahead"
    >
      <ResponsiveContainer width="100%" height={258} minWidth={0}>
        <BarChart
          data={rows}
          margin={{ top: 8, right: 12, left: 2, bottom: 5 }}
        >
          <CartesianGrid stroke="#e8edf2" vertical={false} />
          <XAxis
            dataKey="month"
            tickLine={false}
            axisLine={false}
            tick={{ fill: "#4b6076", fontSize: 11 }}
          />
          <YAxis
            tickFormatter={num}
            tickLine={false}
            axisLine={false}
            tick={{ fill: "#4b6076", fontSize: 11 }}
          />
          <Tooltip formatter={(n) => num(Number(n))} />
          <Bar
            dataKey="bookings"
            name="All arrivals booked"
            fill="#0e2945"
            radius={[4, 4, 0, 0]}
            isAnimationActive={false}
          />
          <Bar
            dataKey="advance"
            name="Booked 30+ days ahead"
            fill="#09a98d"
            radius={[4, 4, 0, 0]}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
