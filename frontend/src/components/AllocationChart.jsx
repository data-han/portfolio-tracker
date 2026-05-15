import React from "react";
import { PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { useCurrency } from "../context/CurrencyContext";

const COLORS = { moomoo: "#fb923c", ibkr: "#7b8bff", syfe: "#22c55e" };
const DEFAULT_COLOR = "#8b90a8";

const CustomTooltip = ({ active, payload, fmt }) => {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div style={{ background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 8, padding: "10px 14px", fontSize: 13 }}>
      <div style={{ fontWeight: 600, textTransform: "capitalize" }}>{d.broker}</div>
      <div style={{ color: "var(--text-secondary)" }}>
        {fmt(d.value, "SGD")} ({d.pct.toFixed(1)}%)
      </div>
    </div>
  );
};

export default function AllocationChart({ summary }) {
  const { fmt } = useCurrency();
  const allocs = summary?.broker_allocations?.filter((a) => a.value > 0) ?? [];

  if (!allocs.length) {
    return (
      <div className="card" style={{ height: 280 }}>
        <div className="card-title">Allocation by Broker</div>
        <div className="loading">No data yet</div>
      </div>
    );
  }

  return (
    <div className="card">
      <div className="card-title">Allocation by Broker</div>
      <ResponsiveContainer width="100%" height={240}>
        <PieChart>
          <Pie data={allocs} dataKey="value" nameKey="broker" cx="50%" cy="50%" innerRadius={55} outerRadius={90} paddingAngle={3}>
            {allocs.map((entry) => (
              <Cell key={entry.broker} fill={COLORS[entry.broker] ?? DEFAULT_COLOR} stroke="transparent" />
            ))}
          </Pie>
          <Tooltip content={<CustomTooltip fmt={fmt} />} />
          <Legend formatter={(value) => (
            <span style={{ color: "var(--text-secondary)", textTransform: "capitalize" }}>{value}</span>
          )} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
