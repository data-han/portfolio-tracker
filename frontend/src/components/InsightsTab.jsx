import React from "react";
import {
  PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
} from "recharts";
import { useCurrency } from "../context/CurrencyContext";

const CLASS_COLORS = {
  Equity: "#7b8bff",
  ETF: "#22c55e",
  REIT: "#fb923c",
  Fund: "#f59e0b",
  Cash: "#8b90a8",
  Bond: "#06b6d4",
  Other: "#6b7280",
};

const GEO_COLORS = {
  US: "#7b8bff",
  Singapore: "#fb923c",
  Global: "#22c55e",
  "Emerging Markets": "#f59e0b",
  "Developed ex-US": "#06b6d4",
  Europe: "#a78bfa",
  China: "#f43f5e",
  Japan: "#34d399",
  "Asia Pacific": "#60a5fa",
  India: "#fbbf24",
  Cash: "#8b90a8",
  Other: "#6b7280",
};

const DEFAULT_COLOR = "#8b90a8";

function DonutChart({ title, data, colorMap }) {
  const { fmt } = useCurrency();

  const tooltip = ({ active, payload }) => {
    if (!active || !payload?.length) return null;
    const d = payload[0].payload;
    return (
      <div style={{
        background: "var(--bg-secondary)", border: "1px solid var(--border)",
        borderRadius: 8, padding: "10px 14px", fontSize: 13,
      }}>
        <div style={{ fontWeight: 600 }}>{d.name}</div>
        <div style={{ color: "var(--text-secondary)" }}>
          {fmt(d.value)} · {d.pct.toFixed(1)}%
        </div>
      </div>
    );
  };

  return (
    <div className="card">
      <div className="card-title">{title}</div>
      <ResponsiveContainer width="100%" height={260}>
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="50%"
            innerRadius={60}
            outerRadius={95}
            paddingAngle={3}
          >
            {data.map((entry) => (
              <Cell key={entry.name} fill={colorMap[entry.name] ?? DEFAULT_COLOR} stroke="transparent" />
            ))}
          </Pie>
          <Tooltip content={tooltip} />
          <Legend
            formatter={(value) => (
              <span style={{ color: "var(--text-secondary)", fontSize: 12 }}>{value}</span>
            )}
          />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

function GeoBar({ data }) {
  const { fmt } = useCurrency();

  const tooltip = ({ active, payload }) => {
    if (!active || !payload?.length) return null;
    const d = payload[0].payload;
    return (
      <div style={{
        background: "var(--bg-secondary)", border: "1px solid var(--border)",
        borderRadius: 8, padding: "10px 14px", fontSize: 13,
      }}>
        <div style={{ fontWeight: 600 }}>{d.name}</div>
        <div style={{ color: "var(--text-secondary)" }}>
          {fmt(d.value)} · {d.pct.toFixed(1)}%
        </div>
      </div>
    );
  };

  const sorted = [...data].filter(d => d.name !== "Cash").sort((a, b) => b.value - a.value);

  return (
    <div className="card">
      <div className="card-title">Geographic Exposure</div>
      <ResponsiveContainer width="100%" height={260}>
        <BarChart data={sorted} layout="vertical" margin={{ left: 16, right: 24, top: 8, bottom: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} />
          <XAxis
            type="number"
            tickFormatter={(v) => `${(v / 1000).toFixed(0)}k`}
            tick={{ fill: "var(--text-secondary)", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="name"
            width={110}
            tick={{ fill: "var(--text-secondary)", fontSize: 12 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip content={tooltip} cursor={{ fill: "var(--bg-secondary)" }} />
          <Bar dataKey="value" radius={[0, 4, 4, 0]}>
            {sorted.map((entry) => (
              <Cell key={entry.name} fill={GEO_COLORS[entry.name] ?? DEFAULT_COLOR} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export default function InsightsTab({ insights }) {
  if (!insights) return <div className="loading">Loading insights…</div>;

  const { by_asset_class, by_geography } = insights;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div className="charts-row">
        <DonutChart title="Asset Class Breakdown" data={by_asset_class} colorMap={CLASS_COLORS} />
        <GeoBar data={by_geography} />
      </div>

      <div className="card">
        <div className="card-title">Summary</div>
        <div style={{ display: "flex", gap: 32, flexWrap: "wrap", padding: "4px 0" }}>
          <div>
            <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 8, textTransform: "uppercase", letterSpacing: "0.06em" }}>By Asset Class</div>
            {by_asset_class.map(d => (
              <div key={d.name} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6, fontSize: 13 }}>
                <span style={{ width: 10, height: 10, borderRadius: 2, background: CLASS_COLORS[d.name] ?? DEFAULT_COLOR, flexShrink: 0 }} />
                <span style={{ width: 70 }}>{d.name}</span>
                <span style={{ color: "var(--text-secondary)" }}>{d.pct.toFixed(1)}%</span>
              </div>
            ))}
          </div>
          <div>
            <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 8, textTransform: "uppercase", letterSpacing: "0.06em" }}>By Geography</div>
            {by_geography.filter(d => d.name !== "Cash" && d.pct >= 0.1).map(d => (
              <div key={d.name} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6, fontSize: 13 }}>
                <span style={{ width: 10, height: 10, borderRadius: 2, background: GEO_COLORS[d.name] ?? DEFAULT_COLOR, flexShrink: 0 }} />
                <span style={{ width: 130 }}>{d.name}</span>
                <span style={{ color: "var(--text-secondary)" }}>{d.pct.toFixed(1)}%</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
