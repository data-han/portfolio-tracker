import React from "react";

function fmtTs(ts) {
  if (!ts) return "never";
  const d = new Date(ts);
  return d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }) +
    " " +
    d.toLocaleDateString("en-GB", { day: "2-digit", month: "short" });
}

export default function StatusBar({ summary, syncing, onSync }) {
  const statuses = summary?.broker_statuses ?? [
    { broker: "moomoo", connected: false, is_stale: true, last_sync: null },
    { broker: "ibkr", connected: false, is_stale: true, last_sync: null },
    { broker: "syfe", connected: false, is_stale: true, last_sync: null },
  ];

  return (
    <div className="status-bar">
      {statuses.map((s) => (
        <span key={s.broker} style={{ display: "flex", alignItems: "center" }}>
          <span
            className={`status-dot ${s.connected && !s.is_stale ? "status-ok" : s.last_sync ? "status-warn" : "status-err"}`}
          />
          <span style={{ textTransform: "capitalize", marginRight: 4 }}>{s.broker}</span>
          <span style={{ color: "var(--text-muted)" }}>
            {s.last_sync ? `synced ${fmtTs(s.last_sync)}` : "offline"}
            {s.is_stale && s.last_sync ? " (stale)" : ""}
          </span>
        </span>
      ))}

      <span style={{ marginLeft: "auto" }}>
        <button
          className="btn btn-primary"
          onClick={onSync}
          disabled={syncing}
          style={{ fontSize: 12, padding: "5px 12px" }}
        >
          {syncing ? "Syncing…" : "Sync Now"}
        </button>
      </span>
    </div>
  );
}
