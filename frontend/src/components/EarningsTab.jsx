import React from "react";
import { useCurrency } from "../context/CurrencyContext";

function fmtDate(ts) {
  if (!ts) return "—";
  return new Date(ts).toLocaleDateString("en-GB", {
    day: "2-digit", month: "short", year: "numeric",
  });
}

const TYPE_COLORS = {
  BUY: "var(--accent-light)",
  SELL: "var(--green)",
  DIVIDEND: "var(--yellow)",
  DEPOSIT: "var(--green)",
  WITHDRAWAL: "var(--red)",
};

export default function EarningsTab({ earnings }) {
  const { fmt } = useCurrency();

  if (!earnings) return <div className="loading">Loading earnings…</div>;

  if (!earnings.length) {
    return (
      <div className="card">
        <div style={{ color: "var(--text-secondary)", padding: "24px", textAlign: "center" }}>
          No transaction history found.
        </div>
      </div>
    );
  }

  return (
    <div className="card table-wrap">
      <table>
        <thead>
          <tr>
            <th>Date</th>
            <th>Broker</th>
            <th>Type</th>
            <th>Ticker</th>
            <th style={{ textAlign: "right" }}>Qty</th>
            <th style={{ textAlign: "right" }}>Price</th>
            <th style={{ textAlign: "right" }}>Amount</th>
            <th style={{ textAlign: "right" }}>Realized P&L</th>
            <th>CCY</th>
          </tr>
        </thead>
        <tbody>
          {earnings.map((t, i) => (
            <tr key={i}>
              <td style={{ color: "var(--text-secondary)" }}>{fmtDate(t.timestamp)}</td>
              <td><span className={`broker-badge broker-${t.broker}`}>{t.broker}</span></td>
              <td>
                <span style={{ color: TYPE_COLORS[t.transaction_type] ?? "var(--text-secondary)", fontWeight: 600, fontSize: 12 }}>
                  {t.transaction_type}
                </span>
              </td>
              <td style={{ fontWeight: 600 }}>{t.ticker}</td>
              <td style={{ textAlign: "right" }}>{t.quantity?.toLocaleString() ?? "—"}</td>
              <td style={{ textAlign: "right" }}>{fmt(t.price, t.currency)}</td>
              <td style={{ textAlign: "right" }}>{fmt(t.amount, t.currency)}</td>
              <td style={{ textAlign: "right", color: (t.realized_pnl ?? 0) >= 0 ? "var(--green)" : "var(--red)" }}>
                {t.realized_pnl ? fmt(t.realized_pnl, t.currency) : "—"}
              </td>
              <td style={{ color: "var(--text-secondary)" }}>{t.currency}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
