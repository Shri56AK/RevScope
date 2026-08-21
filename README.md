# RevScope — B2B Revenue Intelligence Platform

> **Account prioritization + explainable ICP scoring + pipeline intelligence + revenue forecasting**

RevScope is a portfolio-grade GTM / RevOps application built around one practical question:

**Which accounts should a sales team prioritize, why, what should happen next, and how much revenue is realistically at stake?**

It combines account intelligence, an explainable ICP scoring engine, stage-aware next-best actions, probability-weighted pipeline, scenario forecasting, segmentation, activity history, configurable scoring weights, and CSV workflows in one self-contained Flask application.

## Product workflow

```text
Account signals
      │
      ▼
Explainable ICP score ─────► Why this account?
      │                              │
      ▼                              ▼
HIGH / MEDIUM / LOW          Recommended next action
      │                              │
      └──────────────┬───────────────┘
                     ▼
               Pipeline stage
                     │
                     ▼
          Deal value × stage probability
                     │
                     ▼
              Revenue scenarios
```

## Features

### Account intelligence
- Explainable 0–100 ICP scoring
- Configurable scoring weights
- HIGH / MEDIUM / LOW priority classification
- Signal-level score breakdown
- Search and multi-dimensional filters
- Account detail view
- Stage-aware recommended next action
- Action rationale explaining why the account deserves attention
- Activity timeline and stage-change audit trail

### Pipeline & forecasting
- Pipeline value by stage
- Weighted pipeline
- Win rate
- Conservative / expected / optimistic scenarios
- Forecast methodology shown directly in the UI
- Forecast ordering is guaranteed to be **Conservative ≤ Expected ≤ Optimistic**
- Stage probabilities are explicit and documented

### GTM analytics
- Priority distribution
- Average ICP score
- Average deal size
- Pipeline by industry
- Pipeline by geography

### Data workflows
- Add account
- Validate account data before persistence
- Update pipeline stage
- Log stage changes automatically
- Add custom activities
- Import CSV
- Export scored CSV
- Load synthetic demo data
- Reset the workspace to the original demo dataset

## Scoring model

The score is a transparent heuristic, not a machine-learning claim.

Each signal contributes according to its configured weight. The final score is normalized:

```text
ICP score = (sum of weighted signal contributions / sum of configured weights) × 100
```

Priority thresholds:

```text
80–100   HIGH
60–79.9  MEDIUM
0–59.9   LOW
```

Default weights:

| Signal | Weight |
|---|---:|
| Industry fit | 25 |
| Company size | 15 |
| Geography fit | 10 |
| Funding fit | 10 |
| Technology fit | 10 |
| Decision maker | 15 |
| Engagement | 15 |

### Why explainable scoring?

A GTM user should be able to understand why an account received a score. RevScope therefore exposes the contribution of each signal instead of presenting an opaque model prediction.

## Forecast model

Stage probability:

| Stage | Probability |
|---|---:|
| New | 10% |
| Contacted | 20% |
| Qualified | 30% |
| Meeting | 40% |
| Proposal | 60% |
| Negotiation | 80% |
| Won | 100% |
| Lost | 0% |

```text
Weighted value = deal value × stage probability
```

Forecast scenarios:

```text
Conservative = Won value + 65% of weighted open pipeline
Expected     = Won value + 100% of weighted open pipeline
Optimistic   = Won value + 100% of open pipeline
```

The three scenarios are deliberately monotonic so the optimistic case cannot fall below the expected case.

### Why weighted pipeline?

Deal value alone overstates revenue potential because opportunities at different pipeline stages have different likelihoods of closing. Weighted pipeline gives a transparent probability-adjusted view without pretending to be a calibrated statistical forecast.

## Architecture

```text
┌──────────────────────────────────────────────┐
│                 Browser UI                   │
│       HTML / CSS / JavaScript / REST         │
└──────────────────────┬───────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────┐
│                  Flask API                   │
├──────────────────────────────────────────────┤
│ Accounts │ Scoring │ Forecast │ Analytics   │
│ Activity │ Import  │ Export   │ Settings    │
└──────────────────────┬───────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────┐
│                    SQLite                    │
│ Accounts │ Activities │ ICP settings         │
└──────────────────────────────────────────────┘
```

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/accounts` | List scored accounts |
| GET | `/api/accounts/<id>` | Account detail + timeline |
| POST | `/api/accounts` | Create account |
| PATCH | `/api/accounts/<id>` | Update stage/deal/engagement |
| GET | `/api/accounts/<id>/activities` | Activity history |
| POST | `/api/accounts/<id>/activities` | Add activity |
| GET | `/api/metrics` | Dashboard KPIs |
| GET | `/api/analytics` | Segment analytics |
| GET | `/api/forecast` | Forecast scenarios |
| GET | `/api/settings` | ICP weights |
| PUT | `/api/settings` | Update ICP weights |
| POST | `/api/demo` | Load/reset synthetic demo data |
| POST | `/api/demo/reset` | Reset to the six-account demo dataset |
| POST | `/api/import` | Import CSV |
| GET | `/api/export` | Export scored accounts |
| GET | `/api/health` | Health check |

## Validation

RevScope rejects invalid values before writing them to SQLite. Examples include:

- Empty or excessively long company names
- Invalid pipeline stages
- Negative deal values
- Negative employee counts
- Technology fit outside 0–100
- Engagement outside 0–15
- Non-finite numeric values
- Negative ICP weights
- An ICP configuration where every weight is zero

This keeps business rules at the API boundary instead of relying only on browser-side validation.

## CSV format

Minimum:

```csv
company,industry,employees,geography,funding_stage,technology_fit,decision_maker,engagement,deal_value,stage
Acme,SaaS,850,India,Series B,92,1,14,800000,Proposal
```

Only `company` is mandatory; other fields receive safe defaults. Invalid numeric values are rejected by the import endpoint rather than silently creating malformed accounts.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe app.py
```

Open:

```text
http://127.0.0.1:5000
```

The Flask development server binds to all interfaces when started directly and respects the `PORT` environment variable. For deployment, use Gunicorn rather than Flask's development server.

## Demo walkthrough

1. Open RevScope.
2. Click **Load demo data**.
3. Review the five KPI cards.
4. Inspect top account priorities.
5. Open an account and inspect the score explanation.
6. Review the recommended next action and rationale.
7. Add an activity to the timeline.
8. Move a deal from Proposal to Won.
9. Observe the forecast, pipeline and win rate change.
10. Open Analytics and inspect industry/geography segments.
11. Open ICP settings and change weights.
12. Verify account scores recalculate.
13. Export the accounts to CSV.
14. Use **Reset demo** to return to the original six synthetic accounts.

## Tests

The project includes API and business-logic tests covering:

- Score bounds
- Priority thresholds
- Stage probabilities
- Stage-aware recommendations
- Account creation
- Input validation
- Metrics
- Weighted pipeline
- Stage-update activity logging
- Forecast ordering and assumptions
- ICP weight configuration
- CSV export
- Demo reset
- Health endpoint

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## CI

GitHub Actions runs the test suite automatically on pushes and pull requests.

## Docker

```bash
docker build -t revscope .
docker run -p 5000:5000 revscope
```

The included Dockerfile uses Gunicorn and the `PORT` environment variable.

## Deployment

RevScope is intentionally self-contained and can be deployed to any platform that runs a Dockerfile or a Python web process.

### Gunicorn

```bash
gunicorn --bind 0.0.0.0:$PORT app:app
```

### Important persistence note

The demo uses SQLite for portability. On hosting platforms with ephemeral filesystems, SQLite data can disappear after a restart or redeploy. For a real multi-user deployment, move the persistence layer to PostgreSQL and keep the business logic unchanged.

## Engineering decisions

### Why SQLite?
SQLite keeps the portfolio project self-contained and easy to run. A production deployment can move persistence to PostgreSQL without changing the product concepts.

### Why an explainable heuristic instead of an ML model?
The product's primary value is transparent prioritization. A GTM user should be able to understand why an account was prioritized.

### Why stage-aware recommendations?
A good GTM tool should not only rank accounts; it should help a seller decide what to do next. The recommendation therefore changes with pipeline stage.

### Why no external AI dependency?
The application demonstrates useful product and engineering decisions without requiring API keys, paid services, or unreliable external model calls.

## Product decisions worth discussing in an interview

### 1. Prioritization is not just deal size
A large deal with weak ICP fit can be less attractive than a smaller opportunity with strong fit and engagement.

### 2. Forecasts show assumptions
RevScope exposes the probability assumptions rather than labeling a heuristic as an accurate prediction.

### 3. Account scores remain explainable
Every score can be decomposed into its component signals.

### 4. Pipeline events are auditable
Stage transitions automatically create timeline events, allowing users to understand how an opportunity changed over time.

## Production roadmap

- PostgreSQL persistence
- Authentication and role-based access
- CRM integrations
- Account enrichment providers
- Background enrichment jobs
- Redis caching
- Event-driven activity ingestion
- Forecast calibration against historical outcomes
- Organization/workspace isolation
- Structured audit logs
- Observability and structured logging

## Portfolio note

All demo accounts and business data are synthetic. The ICP scoring and forecasting logic are transparent portfolio heuristics and should not be presented as validated predictions for real companies.
