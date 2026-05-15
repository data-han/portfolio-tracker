# Portfolio Tracker

A self-hosted portfolio dashboard that pulls live data from moomoo, Interactive Brokers (IBKR), and Syfe into one unified dark-themed UI. Everything runs on your own machine — no cloud, no subscriptions.

---

## Table of Contents

1. [What This Project Does](#what-this-project-does)
2. [Project Structure](#project-structure)
3. [Tech Stack — What Each Tool Is and Why](#tech-stack--what-each-tool-is-and-why)
   - [Backend](#backend)
   - [Frontend](#frontend)
   - [Infrastructure](#infrastructure)
4. [How Data Flows](#how-data-flows)
5. [File-by-File Breakdown](#file-by-file-breakdown)
6. [Setup Guide](#setup-guide)
7. [Broker Setup](#broker-setup)
8. [Remote Access (Tailscale)](#remote-access-tailscale)
9. [API Reference](#api-reference)
10. [Configuration (.env)](#configuration-env)
11. [Troubleshooting](#troubleshooting)

---

## What This Project Does

The app solves one problem: your investments are spread across multiple brokers (moomoo, IBKR, Syfe), and each has its own app with its own interface. This project pulls all of them into one dashboard so you can see:

- Your total portfolio value across all brokers
- Every open position with current price and P&L
- Historical portfolio value over time (charted)
- All transactions and dividends
- Asset allocation by type and geography

It syncs automatically every 30 minutes and stores everything locally in a database so the dashboard works even when a broker is temporarily offline.

---

## Project Structure

```
portfolio-tracker/
├── backend/                  # Python server — fetches broker data, serves the API
│   ├── app/
│   │   ├── main.py           # Entry point — starts the server
│   │   ├── models.py         # Database table definitions
│   │   ├── database.py       # Database connection setup
│   │   ├── config.py         # Reads settings from .env file
│   │   ├── schemas.py        # Defines the shape of API responses
│   │   ├── scheduler.py      # Runs background sync every 30 minutes
│   │   ├── routers/
│   │   │   └── portfolio.py  # All /portfolio/* API endpoints
│   │   └── brokers/
│   │       ├── moomoo.py     # Fetches data from moomoo OpenD
│   │       ├── ibkr.py       # Fetches data from IBKR TWS/Gateway
│   │       └── syfe.py       # Parses Syfe CSV/PDF exports
│   └── requirements.txt      # Python package dependencies
│
├── frontend/                 # React web app — the visual dashboard
│   ├── src/
│   │   ├── App.jsx           # Root component — layout + tabs
│   │   ├── main.jsx          # React entry point
│   │   ├── services/
│   │   │   └── api.js        # All API calls to the backend
│   │   ├── context/
│   │   │   └── CurrencyContext.jsx  # Global SGD/USD state
│   │   └── components/
│   │       ├── SummaryCards.jsx     # 4 metric cards at the top
│   │       ├── PortfolioChart.jsx   # Line chart of portfolio value
│   │       ├── AllocationChart.jsx  # Pie chart of broker split
│   │       ├── PositionsTable.jsx   # Table of all open positions
│   │       ├── InsightsTab.jsx      # Asset class + geography charts
│   │       ├── EarningsTab.jsx      # Transaction history
│   │       └── StatusBar.jsx        # Broker connection indicators
│   ├── vite.config.js        # Dev server config + proxy rules
│   └── package.json          # Node package dependencies
│
├── data/
│   └── syfe/                 # Drop Syfe CSV exports here
│
├── .env.example              # Template for your environment variables
├── docker-compose.yml        # Runs backend + frontend together in containers
└── portfolio.db              # SQLite database (auto-created on first run)
```

---

## Tech Stack — What Each Tool Is and Why

### Backend

#### Python
The programming language used for the backend. Python is chosen here because it has excellent libraries for connecting to broker APIs (moomoo, IBKR) and parsing files (CSV, PDF). It's also the dominant language in data/finance tooling.

#### FastAPI
**What it is:** A Python framework for building web APIs. An API (Application Programming Interface) is a way for two programs to talk to each other — in this case, the frontend (browser) sends requests to FastAPI, and FastAPI responds with data.

**Why FastAPI:** It's fast, modern, and automatically generates interactive API documentation at `/docs`. You write a Python function, add a decorator like `@router.get("/summary")`, and it becomes an HTTP endpoint the frontend can call.

**Example from this project:**
```python
@router.get("/summary")
def get_summary():
    # FastAPI runs this function when the frontend calls GET /portfolio/summary
    return {"total_value": 50000, "pnl": 1200}
```

#### SQLite
**What it is:** A file-based database. A database stores data in an organised, queryable way — like a structured spreadsheet that programs can read and write efficiently.

**Why SQLite:** Unlike databases like PostgreSQL or MySQL, SQLite is just a single file (`portfolio.db`) on your disk — no server to install or manage. For a personal app like this, it's perfect. It stores all your portfolio snapshots, positions, and transactions so the dashboard works even when brokers are offline.

**What gets stored:**
- `PortfolioSnapshot` — a point-in-time record of your total value (taken every 30 min)
- `Position` — each holding (ticker, quantity, cost, market value)
- `Transaction` — every buy, sell, and dividend

#### SQLAlchemy
**What it is:** An ORM (Object-Relational Mapper). Instead of writing raw SQL queries like `SELECT * FROM positions WHERE broker = 'moomoo'`, you write Python objects and SQLAlchemy translates them into SQL for you.

**Why it's used:** Keeps the code readable and reduces the chance of SQL errors. You define your database tables as Python classes (in `models.py`) and interact with them using Python syntax.

#### APScheduler
**What it is:** A background job scheduler for Python. It lets you run a function on a schedule — like a cron job, but built into your Python app.

**Why it's used:** The app needs to sync broker data every 30 minutes automatically, even when nobody is using the dashboard. APScheduler runs `_do_sync()` in the background on that interval.

#### Uvicorn
**What it is:** A web server that runs FastAPI apps. FastAPI defines the routes and logic; Uvicorn is the engine that listens on a port (`:8000`) and handles incoming HTTP requests.

**Think of it like:** FastAPI is the restaurant menu and kitchen. Uvicorn is the front door that lets customers (the browser) in.

#### pdfplumber + pandas
- **pdfplumber** — reads and extracts text/tables from PDF files. Used to parse Syfe PDF statements.
- **pandas** — a data manipulation library. Used to process CSV files and do calculations (e.g., summing positions, computing P&L).

#### httpx
**What it is:** A Python HTTP client — it makes HTTP requests to other servers, similar to how a browser does.

**Why it's used:** To fetch the USD/SGD exchange rate from an external API once per hour (cached, so it doesn't spam the rate source).

---

### Frontend

#### React
**What it is:** A JavaScript library for building user interfaces. Instead of manually updating HTML when data changes, React lets you define *components* — reusable UI pieces — and it automatically re-renders them when the underlying data changes.

**Why React:** The dashboard has lots of moving parts (charts, tables, cards, status indicators) that all need to update when new data arrives. React handles this efficiently. Each file in `src/components/` is a React component.

**Think of it like:** React is like building with LEGO — each component is a block, and you assemble them into a page.

#### Vite
**What it is:** A build tool and development server for frontend projects.

**Why it's used:** Two reasons:
1. During development, it serves your React app on `http://localhost:3000` with hot-reload (changes appear instantly without refreshing).
2. For production, it bundles all your JavaScript files into optimised, minified files that load fast in the browser.

It also handles **proxying** — when the frontend calls `/portfolio/summary`, Vite forwards that request to `http://localhost:8000/portfolio/summary` (the backend), so the browser doesn't hit CORS issues.

#### Recharts
**What it is:** A charting library for React. It provides pre-built chart components (line charts, pie charts, bar charts) that you feed data into.

**Why it's used:** Building charts from scratch is complex. Recharts gives you production-quality charts with minimal code. Used for the portfolio value line chart and the allocation pie chart.

#### Axios
**What it is:** A JavaScript library for making HTTP requests from the browser.

**Why it's used:** The frontend needs to periodically call the backend API (e.g., `GET /portfolio/summary`) to get fresh data. Axios handles this with a cleaner API than the browser's built-in `fetch`.

---

### Infrastructure

#### Docker & Docker Compose
**What it is:** Docker is a tool that packages an application and all its dependencies into a *container* — a self-contained environment that runs the same way on any machine.

**Docker Compose** lets you define and run multiple containers together. This project has two: one for the backend, one for the frontend.

**Why it's used:** Without Docker, you'd need to manually install Python, Node.js, and all the right package versions on every machine you want to run this on. Docker packages everything up so it "just works" anywhere.

**When to use Docker vs running directly:** During development, running directly (`uvicorn ...` and `npm run dev`) is faster. Docker Compose is better for a stable, always-on deployment.

#### Tailscale
**What it is:** A VPN (Virtual Private Network) that connects your devices over an encrypted tunnel — without opening any ports on your router.

**Why it's used:** The dashboard runs on your Mac at home. Tailscale lets you access it from your phone anywhere in the world via `http://100.x.x.x:3000`, as if your phone were on the same network as your Mac.

**Why not just expose port 3000 to the internet:** That would be a security risk. Tailscale keeps it private — only devices logged into your Tailscale account can access it.

---

## How Data Flows

```
Every 30 minutes (or on "Sync Now"):
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│ moomoo OpenD│     │ IBKR TWS/GW │     │ Syfe CSVs   │
│  (local SDK)│     │ (Flex XML)  │     │  (file scan)│
└──────┬──────┘     └──────┬──────┘     └──────┬──────┘
       │                   │                   │
       └───────────────────┼───────────────────┘
                           │
                    ┌──────▼──────┐
                    │  backend/   │
                    │  FastAPI    │  ← aggregates, normalises data
                    └──────┬──────┘
                           │ writes
                    ┌──────▼──────┐
                    │  SQLite DB  │  ← portfolio.db (snapshots, positions, transactions)
                    └──────┬──────┘
                           │ reads (every 60s)
                    ┌──────▼──────┐
                    │  frontend/  │
                    │   React     │  ← renders charts, tables, cards
                    └─────────────┘
                           │
                    ┌──────▼──────┐
                    │   Browser   │  ← what you see
                    └─────────────┘
```

**Key point:** The frontend never talks directly to brokers. It only talks to the FastAPI backend, which acts as the single source of truth. The database acts as a buffer — if moomoo is offline, the last cached data is still served.

---

## File-by-File Breakdown

### Backend

| File | What it does |
|---|---|
| `app/main.py` | Creates the FastAPI app, registers routes, starts the scheduler on startup |
| `app/models.py` | Defines the 3 database tables: `PortfolioSnapshot`, `Position`, `Transaction` |
| `app/database.py` | Creates the SQLite connection and gives out database sessions |
| `app/config.py` | Reads all environment variables from `.env` using Pydantic settings |
| `app/schemas.py` | Defines what the API responses look like (the shape of JSON objects returned) |
| `app/scheduler.py` | Sets up APScheduler to call `sync_all()` every N minutes |
| `app/routers/portfolio.py` | All 6 API endpoints — fetches from DB and returns formatted data |
| `app/brokers/moomoo.py` | Connects to moomoo OpenD via the moomoo SDK, fetches positions + trades |
| `app/brokers/ibkr.py` | Connects to IBKR Flex Web Service, parses XML for positions + trades |
| `app/brokers/syfe.py` | Scans `data/syfe/` folder, parses CSV/PDF files into positions + snapshots |

### Frontend

| File | What it does |
|---|---|
| `src/App.jsx` | Top-level component — tab layout (Positions / Insights / Earnings), polls API every 60s |
| `src/main.jsx` | Entry point — mounts the React app into the HTML page |
| `src/services/api.js` | All Axios calls to the backend (one function per endpoint) |
| `src/context/CurrencyContext.jsx` | Global state for SGD/USD toggle — any component can read/set the currency |
| `src/components/SummaryCards.jsx` | 4 metric cards: Total Value, Unrealized P&L, Realized P&L, Total P&L |
| `src/components/PortfolioChart.jsx` | Line chart of portfolio value over the last 90 days |
| `src/components/AllocationChart.jsx` | Pie chart of how much is in each broker |
| `src/components/PositionsTable.jsx` | Table of all open positions with cost, market value, P&L per row |
| `src/components/InsightsTab.jsx` | Bar/pie charts broken down by asset class and geography |
| `src/components/EarningsTab.jsx` | Scrollable list of all transactions (buys, sells, dividends) |
| `src/components/StatusBar.jsx` | Shows each broker as connected / offline / stale |

---

## Setup Guide

### Option A — Run Directly (recommended for development)

**1. Backend**
```bash
cd backend
python -m venv .venv              # creates an isolated Python environment
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt   # installs all Python dependencies

cp ../.env.example .env           # copy the config template, then edit it
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

`--reload` means the server restarts automatically when you edit a Python file.

**2. Frontend**
```bash
cd frontend
npm install         # installs all Node dependencies (listed in package.json)
npm run dev         # starts the dev server at http://localhost:3000
```

Open `http://localhost:3000` in your browser.

---

### Option B — Docker Compose (recommended for stable deployment)

```bash
cp .env.example .env          # edit as needed
docker compose up --build
```

> **macOS/Windows note:** Docker Desktop cannot use `network_mode: host`. In `docker-compose.yml`, remove that line and set `MOOMOO_HOST=host.docker.internal` and `IBKR_HOST=host.docker.internal` in your `.env`. This tells the container to reach services running on your Mac/Windows host machine.

---

## Broker Setup

### moomoo OpenD

moomoo OpenD is a local gateway app that exposes your moomoo account data to third-party programs via an API.

1. Download **moomoo OpenD** from the [moomoo OpenAPI page](https://www.moomoo.com/openapi)
2. Run it — it listens on `127.0.0.1:11111` by default
3. Log in with your moomoo account inside OpenD
4. Leave the `.env` defaults (`MOOMOO_HOST=127.0.0.1`, `MOOMOO_PORT=11111`) unless you changed the OpenD port

### Interactive Brokers (TWS / IB Gateway)

TWS (Trader Workstation) or IB Gateway is IBKR's desktop app. It exposes a socket API that this app connects to.

1. Open **TWS** or **IB Gateway** and log in
2. Go to **File → Global Configuration → API → Settings**
   - Enable **"Enable ActiveX and Socket Clients"**
   - Set **Socket port** to `7496` (live) or `7497` (paper)
   - Add `127.0.0.1` to the **Trusted IPs** list
3. In `.env`:
   - Set `IBKR_USE_PAPER=true` if using a paper/demo account
   - Change `IBKR_CLIENT_ID` if another app is already using client ID 1

### Syfe CSV Import

Syfe doesn't have a live API, so data is imported via CSV export.

1. In the Syfe app, export your portfolio history as CSV
2. Drop the file(s) into `./data/syfe/`
3. The backend auto-parses on the next sync (or hit **Sync Now** in the UI)

Supported column formats (case-insensitive):

| Type | Expected columns |
|---|---|
| Portfolio snapshots | `Date`, `Portfolio`, `Value`, `Returns` |
| Transactions | `Date`, `Type`, `Ticker`, `Quantity`, `Price`, `Amount` |

---

## Remote Access (Tailscale)

Tailscale creates a private, encrypted network between your devices. No port forwarding or router config needed.

1. Install Tailscale on your Mac: [tailscale.com/download](https://tailscale.com/download)
2. Install the Tailscale app on your phone
3. Sign in to the **same Tailscale account** on both devices
4. Find your Mac's Tailscale IP: `tailscale ip -4` (looks like `100.x.x.x`)
5. On your phone browser: `http://100.x.x.x:3000`

---

## API Reference

These are the endpoints the frontend calls. You can also call them manually for debugging, or explore them interactively at `http://localhost:8000/docs`.

| Method | Endpoint | What it returns |
|---|---|---|
| `GET` | `/health` | Connection status for each broker (connected / offline / stale) |
| `GET` | `/portfolio/summary` | Total value, P&L breakdown, broker allocations |
| `GET` | `/portfolio/positions` | All open positions across brokers |
| `GET` | `/portfolio/history?days=90` | Daily snapshots for the portfolio chart |
| `GET` | `/portfolio/earnings` | Transaction and dividend history |
| `POST` | `/portfolio/sync` | Triggers an immediate data refresh from all brokers |

---

## Configuration (.env)

Copy `.env.example` to `.env` and edit these values:

| Variable | Default | What it controls |
|---|---|---|
| `MOOMOO_HOST` | `127.0.0.1` | Where moomoo OpenD is running |
| `MOOMOO_PORT` | `11111` | moomoo OpenD port |
| `IBKR_HOST` | `127.0.0.1` | Where TWS / IB Gateway is running |
| `IBKR_LIVE_PORT` | `7496` | IBKR live account socket port |
| `IBKR_PAPER_PORT` | `7497` | IBKR paper account socket port |
| `IBKR_USE_PAPER` | `false` | Set `true` to use the paper/demo account |
| `IBKR_CLIENT_ID` | `1` | IB API client ID — must be unique per connected app |
| `SYFE_DATA_DIR` | `../data/syfe` | Folder where Syfe CSVs are dropped |
| `DATABASE_URL` | `sqlite:///./portfolio.db` | Where the SQLite database file lives |
| `SYNC_INTERVAL_MINUTES` | `30` | How often the background sync runs |

---

## Security Notes

- All data stays on your machine — no portfolio data is sent externally
- The only outbound call is fetching the USD/SGD exchange rate (cached 1 hour)
- No login/auth layer — Tailscale handles access control at the network level
- Account numbers and credentials are never logged

---

## Troubleshooting

**Backend won't start**
```bash
# Make sure you're in the backend/ directory with the venv active
cd backend && source .venv/bin/activate
uvicorn app.main:app --reload
```

**moomoo shows "offline"**
- Confirm OpenD is running: look for the OpenD tray icon or run `ps aux | grep OpenD`
- The dashboard still shows last cached data from SQLite

**IBKR shows "offline"**
- TWS or IB Gateway must be open and logged in
- Check that API is enabled in Global Configuration (see Broker Setup above)
- Try incrementing `IBKR_CLIENT_ID` if another app is already using ID 1

**Syfe data not appearing**
- Drop CSV files into `./data/syfe/` then click **Sync Now** in the UI
- Check the backend terminal logs for parse warnings — column names may differ across export versions
