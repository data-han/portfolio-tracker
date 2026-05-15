import React from "react";
import { useCurrency } from "../context/CurrencyContext";

function fmtPnl(fmt, n, fromCurrency) {
  if (n == null) return "—";
  const prefix = n >= 0 ? "+" : "";
  return prefix + fmt(n, fromCurrency);
}

export default function SummaryCards({ summary }) {
  const { fmt } = useCurrency();

  if (!summary) {
    return (
      <div className="summary-grid">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="summary-card">
            <div className="card-title">Loading…</div>
            <div className="summary-value">—</div>
          </div>
        ))}
      </div>
    );
  }

  const cards = [
    {
      label: "Total Portfolio Value",
      value: fmt(summary.total_value, "SGD"),
      cls: "",
    },
    {
      label: "Unrealized P&L",
      value: fmtPnl(fmt, summary.total_unrealized_pnl, "SGD"),
      cls: summary.total_unrealized_pnl >= 0 ? "pnl-positive" : "pnl-negative",
    },
    {
      label: "Realized P&L",
      value: fmtPnl(fmt, summary.total_realized_pnl, "SGD"),
      cls: summary.total_realized_pnl >= 0 ? "pnl-positive" : "pnl-negative",
    },
    {
      label: "Total P&L",
      value: fmtPnl(fmt, summary.total_pnl, "SGD"),
      cls: summary.total_pnl >= 0 ? "pnl-positive" : "pnl-negative",
    },
  ];

  return (
    <div className="summary-grid">
      {cards.map((c) => (
        <div key={c.label} className="summary-card">
          <div className="card-title">{c.label}</div>
          <div className={`summary-value ${c.cls}`}>{c.value}</div>
        </div>
      ))}
    </div>
  );
}
