import React, { useState, useEffect, useCallback } from "react";
import { CurrencyProvider, useCurrency } from "./context/CurrencyContext";
import SummaryCards from "./components/SummaryCards";
import PortfolioChart from "./components/PortfolioChart";
import AllocationChart from "./components/AllocationChart";
import PositionsTable from "./components/PositionsTable";
import EarningsTab from "./components/EarningsTab";
import InsightsTab from "./components/InsightsTab";
import StatusBar from "./components/StatusBar";
import { getSummary, getPositions, getHistory, getEarnings, getInsights, triggerSync } from "./services/api";

const TABS = ["Positions", "Insights", "Earnings / History"];

function Dashboard() {
  const { currency, setCurrency } = useCurrency();
  const [activeTab, setActiveTab] = useState(0);
  const [summary, setSummary] = useState(null);
  const [positions, setPositions] = useState(null);
  const [history, setHistory] = useState(null);
  const [earnings, setEarnings] = useState(null);
  const [insights, setInsights] = useState(null);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState(null);

  const loadAll = useCallback(async () => {
    try {
      const [s, p, h, e, i] = await Promise.all([
        getSummary(),
        getPositions(),
        getHistory(),
        getEarnings(),
        getInsights(),
      ]);
      setSummary(s);
      setPositions(p.positions);
      setHistory(h);
      setEarnings(e);
      setInsights(i);
      setError(null);
    } catch {
      setError("Failed to load data — is the backend running on port 8000?");
    }
  }, []);

  useEffect(() => {
    loadAll();
    const id = setInterval(loadAll, 60_000);
    return () => clearInterval(id);
  }, [loadAll]);

  async function handleSync() {
    setSyncing(true);
    try {
      await triggerSync();
      await loadAll();
    } catch {
      setError("Sync failed — check backend logs.");
    } finally {
      setSyncing(false);
    }
  }

  return (
    <div className="app">
      <header className="header">
        <div className="header-title">📈 Portfolio Tracker</div>
        <div className="header-actions">
          <div className="currency-toggle">
            <button
              className={`toggle-btn ${currency === "SGD" ? "active" : ""}`}
              onClick={() => setCurrency("SGD")}
            >
              SGD
            </button>
            <button
              className={`toggle-btn ${currency === "USD" ? "active" : ""}`}
              onClick={() => setCurrency("USD")}
            >
              USD
            </button>
          </div>
          <button className="btn btn-primary" onClick={handleSync} disabled={syncing}>
            {syncing ? "Syncing…" : "Sync Now"}
          </button>
        </div>
      </header>

      <main className="main">
        {error && <div className="error-msg" style={{ marginBottom: 20 }}>{error}</div>}
        <SummaryCards summary={summary} />
        <div className="charts-row">
          <PortfolioChart history={history} />
          <AllocationChart summary={summary} />
        </div>
        <div className="tabs">
          {TABS.map((t, i) => (
            <button
              key={t}
              className={`tab ${activeTab === i ? "active" : ""}`}
              onClick={() => setActiveTab(i)}
            >
              {t}
            </button>
          ))}
        </div>
        {activeTab === 0 && <PositionsTable positions={positions} summary={summary} />}
        {activeTab === 1 && <InsightsTab insights={insights} />}
        {activeTab === 2 && <EarningsTab earnings={earnings} />}
      </main>

      <StatusBar summary={summary} syncing={syncing} onSync={handleSync} />
    </div>
  );
}

export default function App() {
  return (
    <CurrencyProvider>
      <Dashboard />
    </CurrencyProvider>
  );
}
