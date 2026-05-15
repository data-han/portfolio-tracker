import React, { useState, useMemo } from "react";
import { useCurrency } from "../context/CurrencyContext";

function fmtQty(n) {
  if (n == null) return "—";
  return n.toLocaleString("en-US", { maximumFractionDigits: 4 });
}

function fmtPct(n) {
  if (n == null) return "—";
  return (n >= 0 ? "+" : "") + n.toFixed(2) + "%";
}

const COLS = [
  { key: "ticker", label: "Ticker" },
  { key: "broker", label: "Broker" },
  { key: "name", label: "Name" },
  { key: "quantity", label: "Qty", align: "right" },
  { key: "avg_cost", label: "Avg Cost", align: "right" },
  { key: "current_price", label: "Price", align: "right" },
  { key: "market_value", label: "Mkt Value", align: "right" },
  { key: "unrealized_pnl", label: "Unreal. P&L", align: "right" },
  { key: "pnl_pct", label: "% Chg", align: "right" },
  { key: "asset_class", label: "Class" },
];

const COL_COUNT = COLS.length;

const BROKER_LABELS = {
  moomoo: "Moomoo",
  ibkr: "IBKR / Interactive Brokers",
  syfe: "Syfe",
};

function brokerLabel(broker) {
  return BROKER_LABELS[broker] ?? broker;
}

function sortRows(rows, key, dir) {
  return [...rows].sort((a, b) => {
    const av = a[key] ?? "";
    const bv = b[key] ?? "";
    return typeof av === "number"
      ? (av - bv) * dir
      : String(av).localeCompare(String(bv)) * dir;
  });
}

function GroupHeader({ label, count, totalValue, totalPnl, fmt, pnlLabel = "P&L" }) {
  return (
    <tr style={{ background: "var(--bg-secondary)" }}>
      <td
        colSpan={COL_COUNT}
        style={{
          padding: "8px 12px",
          fontWeight: 700,
          fontSize: 12,
          textTransform: "uppercase",
          letterSpacing: "0.07em",
          color: "var(--text-secondary)",
          borderBottom: "1px solid var(--border)",
          borderTop: "2px solid var(--border)",
        }}
      >
        <span style={{ color: "var(--text-primary)", marginRight: 10 }}>{label}</span>
        <span style={{ marginRight: 16 }}>{count} position{count !== 1 ? "s" : ""}</span>
        <span style={{ marginRight: 6 }}>Mkt Value {fmt(totalValue)}</span>
        <span style={{ color: totalPnl >= 0 ? "var(--green)" : "var(--red)" }}>
          &nbsp;·&nbsp;{pnlLabel} {(totalPnl >= 0 ? "+" : "") + fmt(totalPnl)}
        </span>
      </td>
    </tr>
  );
}

function PositionRows({ rows, fmt }) {
  return rows.map((p, i) => (
    <tr key={i}>
      <td style={{ fontWeight: 600 }}>{p.ticker}</td>
      <td><span className={`broker-badge broker-${p.broker}`}>{p.broker}</span></td>
      <td style={{ color: "var(--text-secondary)", maxWidth: 160, overflow: "hidden", textOverflow: "ellipsis" }}>
        {p.name}
      </td>
      <td style={{ textAlign: "right" }}>{fmtQty(p.quantity)}</td>
      <td style={{ textAlign: "right" }}>{fmt(p.avg_cost, p.currency)}</td>
      <td style={{ textAlign: "right" }}>{fmt(p.current_price, p.currency)}</td>
      <td style={{ textAlign: "right" }}>{fmt(p.market_value, p.currency)}</td>
      <td style={{ textAlign: "right", color: p.unrealized_pnl >= 0 ? "var(--green)" : "var(--red)" }}>
        {(p.unrealized_pnl >= 0 ? "+" : "") + fmt(p.unrealized_pnl, p.currency)}
      </td>
      <td style={{ textAlign: "right", color: p.pnl_pct >= 0 ? "var(--green)" : "var(--red)" }}>
        {fmtPct(p.pnl_pct)}
      </td>
      <td style={{ color: "var(--text-secondary)" }}>{p.asset_class}</td>
    </tr>
  ));
}

function brokerSnapshotDate(summary, broker) {
  if (!summary?.broker_statuses) return null;
  const status = summary.broker_statuses.find(s => s.broker === broker);
  if (!status?.last_sync) return null;
  return new Date(status.last_sync);
}

export default function PositionsTable({ positions, summary }) {
  const { fmt, convert } = useCurrency();
  const [sortKey, setSortKey] = useState("market_value");
  const [sortDir, setSortDir] = useState(-1);

  const BROKER_ORDER = ["moomoo", "ibkr", "syfe"];

  const groups = useMemo(() => {
    if (!positions) return [];
    const byBroker = {};
    for (const p of positions) {
      if (!byBroker[p.broker]) byBroker[p.broker] = [];
      byBroker[p.broker].push(p);
    }
    const order = [...BROKER_ORDER, ...Object.keys(byBroker).filter(b => !BROKER_ORDER.includes(b))];
    return order
      .filter(b => byBroker[b]?.length)
      .map(broker => {
        const rows = sortRows(byBroker[broker], sortKey, sortDir);
        const totals = rows.reduce(
          (acc, p) => ({
            value: acc.value + convert(p.market_value ?? 0, p.currency ?? "USD"),
            pnl: acc.pnl + convert(p.unrealized_pnl ?? 0, p.currency ?? "USD"),
          }),
          { value: 0, pnl: 0 }
        );
        return { broker, rows, totals };
      });
  }, [positions, sortKey, sortDir, convert]);

  function handleSort(key) {
    if (key === sortKey) setSortDir(d => -d);
    else { setSortKey(key); setSortDir(-1); }
  }

  function sortIcon(key) {
    if (key !== sortKey) return " ↕";
    return sortDir === -1 ? " ↓" : " ↑";
  }

  if (!positions) return <div className="loading">Loading positions…</div>;

  if (!groups.length) {
    return (
      <div className="card">
        <div style={{ color: "var(--text-secondary)", padding: "24px", textAlign: "center" }}>
          No positions found. Trigger a sync to load broker data.
        </div>
      </div>
    );
  }

  return (
    <div className="card table-wrap">
      <table>
        <thead>
          <tr>
            {COLS.map(c => (
              <th key={c.key} onClick={() => handleSort(c.key)} style={{ textAlign: c.align ?? "left" }}>
                {c.label}{sortIcon(c.key)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {groups.map(({ broker, rows, totals }) => (
            <React.Fragment key={broker}>
              <GroupHeader
                label={brokerLabel(broker)}
                count={rows.length}
                totalValue={totals.value}
                totalPnl={totals.pnl}
                fmt={(v) => fmt(v)}
                pnlLabel={broker === "syfe" ? (() => {
                  const d = brokerSnapshotDate(summary, "syfe");
                  const month = d ? d.toLocaleString("en-US", { month: "short", year: "numeric" }) : "";
                  return `Monthly Return${month ? ` (${month})` : ""}`;
                })() : "P&L"}
              />
              <PositionRows rows={rows} fmt={fmt} />
            </React.Fragment>
          ))}
        </tbody>
      </table>
    </div>
  );
}
