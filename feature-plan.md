# AssetHub — Feature Plan

## Phase 1: Foundation (Core Portfolio Management)
- **User auth** — register, login, password reset
    - Not necessary, It will be a personal app so I'll just run in my machine, no more users.
- **Asset CRUD** — manually add/edit/delete investments (stocks, REITs, fixed income, crypto, custom)
    - yes
- **Portfolio management** — create multiple portfolios grouped by goal/strategy
    - Not necessary
- **Transaction history** — buy/sell entries with date, quantity, price
    - yes
- **B3 Integration** - Import data
    - yes, If there is a free integration available

## Phase 2: Performance & Analytics
- **Portfolio dashboard** — total invested, current value, profit/loss (R$ and %)
    - yes
- **Benchmark comparison** — compare returns vs. CDI, IPCA, IBOV, IFIX, savings rate
    - yes
- **Asset allocation chart** — breakdown by asset class, sector, broker
    - yes
- **Individual asset detail** — cost basis, current price, gain/loss, % of portfolio
    - yes

## Phase 3: Income Tracking
- **Dividend/income log** — record received dividends, JCP, coupons, interest
    - Not necessary
- **Income calendar** — scheduled and past income events per asset
    - Not necessary
- **Passive income summary** — monthly/annual income totals with projections
    - Not necessary

## Phase 4: Market Data Integration
- **Price feeds** — integrate a public API (e.g. `yfinance`, `brapi.dev`, Alpha Vantage) to auto-update prices for stocks, REITs, ETFs
    - Not necessary
- **Fixed income rates** — fetch CDI/IPCA/SELIC rates from the Brazilian Central Bank API (BCB)
    - Not necesary

## Phase 5: Reports & Utilities
- **Tax report** — export positions summary (quantity, average cost, current price) as CSV/PDF for IR filing
- **FGC protection indicator** — flag fixed income assets above R$250k per institution
    - Not necessary
- **Inflation-adjusted return** — show real return after IPCA
    - Not necessary
- **Risk/return scatter chart** — visualize portfolio composition by volatility vs. return
    - Not necessary

---

## Suggested Tech Stack

| Layer | Choice | Will do? |
|---|---|
| Backend | Django + Django REST Framework | yes |
| Frontend | Django templates + HTMX + Django crispy forms for CRUD's | yes |
| Charts | Chart.js | yes |
| DB | PostgreSQL | yes |
| Task queue | Celery + Redis (for price updates) | Not necessary |
| Auth | django-allauth | Not necessary |

---