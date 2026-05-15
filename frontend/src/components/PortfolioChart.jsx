import React from "react";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { useCurrency } from "../context/CurrencyContext";

function fmtDate(ts) {
  if (!ts) return "";
  const d = new Date(ts);
  return d.toLocaleDateString("en-GB", { day: "2-digit", month: "short" });
}

const CustomTooltip = ({ active, payload, label, fmt }) => {
  if (!active || !payload?.length) return null;
  return (
    <div style={{ background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 8, padding: "10px 14px", fontSize: 13 }}>
      <div style={{ color: "var(--text-secondary)", marginBottom: 4 }}>{label}</div>
      {payload.map((p) => (
        <div key={p.dataKey} style={{ color: p.color }}>
          {p.name}: {fmt(p.value, "SGD")}
        </div>
      ))}
    </div>
  );
};

export default function PortfolioChart({ history }) {
  const { fmt, currency } = useCurrency();

  if (!history || history.length === 0) {
    return (
      <div className="card" style={{ height: 280 }}>
        <div className="card-title">Portfolio Value Over Time</div>
        <div className="loading">No history data yet — data populates after first sync</div>
      </div>
    );
  }

  const data = history.map((h) => ({ date: fmtDate(h.timestamp), value: h.total_value, pnl: h.unrealized_pnl }));

  const tickFmt = (n) => {
    const converted = n; // already SGD from backend; context.convert handles display
    if (Math.abs(converted) >= 1_000_000) return currency + " " + (converted / 1_000_000).toFixed(1) + "M";
    if (Math.abs(converted) >= 1_000) return currency + " " + (converted / 1_000).toFixed(0) + "K";
    return currency + " " + converted.toFixed(0);
  };

  return (
    <div className="card">
      <div className="card-title">Portfolio Value Over Time</div>
      <ResponsiveContainer width="100%" height={240}>
        <AreaChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="valueGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#5c6ef8" stopOpacity={0.25} />
              <stop offset="95%" stopColor="#5c6ef8" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
          <XAxis dataKey="date" tick={{ fill: "var(--text-secondary)", fontSize: 11 }} axisLine={false} tickLine={false} interval="preserveStartEnd" />
          <YAxis tickFormatter={tickFmt} tick={{ fill: "var(--text-secondary)", fontSize: 11 }} axisLine={false} tickLine={false} width={72} />
          <Tooltip content={<CustomTooltip fmt={fmt} />} />
          <Area type="monotone" dataKey="value" name="Total Value" stroke="#5c6ef8" strokeWidth={2} fill="url(#valueGrad)" dot={false} activeDot={{ r: 4, fill: "#5c6ef8" }} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
