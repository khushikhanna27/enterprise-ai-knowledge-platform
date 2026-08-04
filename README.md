# Real-Time Fraud Detection & Risk Analytics Platform

Python | XGBoost | Kafka | FastAPI | PostgreSQL | React | Docker | SHAP

A real-time fraud detection system that streams financial transactions through Kafka,
scores them with a trained XGBoost model, explains every decision with SHAP, applies a
rule-based risk validation layer, and surfaces everything on a live React dashboard.

## Architecture

```
                      ┌───────────────────┐
   Transaction        │  Kafka Producer    │
   Generator  ───────▶│  (simulates a live │
                       │   payment stream)  │
                       └─────────┬──────────┘
                                 │  topic: transactions
                                 ▼
                       ┌───────────────────┐
                       │  Kafka Consumer /  │
                       │  Fraud Scoring     │
                       │  Service           │
                       │  - XGBoost model   │
                       │  - SHAP explainer  │
                       │  - Rule engine     │
                       └─────────┬──────────┘
                                 │  writes scored txns + alerts
                                 ▼
                       ┌───────────────────┐        ┌────────────────┐
                       │   PostgreSQL       │◀──────▶│   FastAPI       │
                       │   (transactions,   │        │   REST + WS API │
                       │    alerts, stats)  │        └────────┬────────┘
                       └───────────────────┘                 │
                                                               ▼
                                                     ┌───────────────────┐
                                                     │   React Dashboard  │
                                                     │  - live feed        │
                                                     │  - risk charts      │
                                                     │  - SHAP explainer   │
                                                     │  - alerts panel     │
                                                     └───────────────────┘
```

## Project layout

```
fraud-detection-platform/
├── docker-compose.yml          # spins up Kafka, Zookeeper, Postgres, backend, frontend
├── init.sql                    # Postgres schema
├── backend/
│   ├── requirements.txt
│   ├── Dockerfile
│   └── app/
│       ├── main.py             # FastAPI app entrypoint (REST + WebSocket)
│       ├── config.py           # env-driven settings
│       ├── database.py         # SQLAlchemy engine/session
│       ├── models.py           # ORM models
│       ├── schemas.py          # Pydantic schemas
│       ├── ml/
│       │   ├── generate_synthetic_data.py   # builds a realistic labeled dataset
│       │   ├── train_model.py               # trains + saves the XGBoost model
│       │   ├── model_utils.py               # load model / feature engineering
│       │   ├── explainability.py            # SHAP explainer wrapper
│       │   └── risk_rules.py                # rule-based validation layer
│       ├── kafka/
│       │   ├── producer.py     # streams synthetic transactions onto Kafka
│       │   └── consumer.py     # consumes, scores, persists, broadcasts
│       ├── routers/
│       │   ├── transactions.py
│       │   ├── analytics.py
│       │   └── alerts.py
│       └── services/
│           ├── fraud_service.py     # scoring pipeline (model + SHAP + rules)
│           └── ws_manager.py        # WebSocket broadcast manager
└── frontend/
    ├── package.json
    ├── Dockerfile
    └── src/
        ├── main.jsx / App.jsx
        ├── api/client.js
        └── components/
            ├── Dashboard.jsx
            ├── StatsCards.jsx
            ├── TransactionFeed.jsx
            ├── RiskChart.jsx
            ├── ShapExplainer.jsx
            └── AlertsPanel.jsx
```

## Quick start (Docker — recommended)

```bash
cd fraud-detection-platform
docker compose up --build
```

This starts Zookeeper, Kafka, Postgres, the FastAPI backend (which auto-trains the
XGBoost model on first boot if no model file exists), the Kafka producer (transaction
generator), the Kafka consumer (fraud scoring worker), and the React frontend.

- API + docs: http://localhost:8000/docs
- Dashboard:   http://localhost:5173
- Postgres:    localhost:5432 (user: fraud_user / pass: fraud_pass / db: frauddb)

## Running locally without Docker

1. **Postgres & Kafka**: easiest to still run these two via Docker:
   `docker compose up zookeeper kafka postgres`

2. **Backend**
   ```bash
   cd backend
   python -m venv venv && source venv/bin/activate
   pip install -r requirements.txt
   python -m app.ml.generate_synthetic_data
   python -m app.ml.train_model
   uvicorn app.main:app --reload --port 8000
   ```

3. **Kafka producer** (in a second terminal, simulates live transactions)
   ```bash
   cd backend && source venv/bin/activate
   python -m app.kafka.producer
   ```

4. **Kafka consumer** (in a third terminal, scores + persists + broadcasts)
   ```bash
   cd backend && source venv/bin/activate
   python -m app.kafka.consumer
   ```

5. **Frontend**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## How the fraud scoring pipeline works

1. **Feature engineering** (`ml/model_utils.py`) turns each raw transaction into model
   features: amount z-score vs. the card's historical average, transaction velocity
   (txns in the last hour), hour-of-day, merchant-category risk encoding, distance from
   the cardholder's home location, and a new-device/new-merchant flag.
2. **XGBoost model** (`ml/train_model.py`) is trained on a synthetic-but-realistic
   dataset with an ~2% fraud rate, mirroring real-world class imbalance, and evaluated
   with precision/recall/ROC-AUC.
3. **SHAP explainability** (`ml/explainability.py`) computes a `TreeExplainer` and
   returns the top contributing features (with signed SHAP values) for every scored
   transaction, so investigators see *why* a transaction was flagged.
4. **Rule-based validation** (`ml/risk_rules.py`) runs independent, transparent rules
   (impossible travel, high-velocity bursts, blacklisted merchant categories, round-trip
   amounts, odd-hour high-value spend). Rule hits can escalate a borderline
   model score into a firm alert, which keeps the system auditable, not just a black box.
5. **Fraud service** (`services/fraud_service.py`) combines the model probability, SHAP
   explanation, and rule signals into a final `risk_score` (0-100) and `decision`
   (`approve` / `review` / `decline`).
6. Every scored transaction is persisted to Postgres and pushed over a WebSocket to the
   React dashboard for a live feed, along with alerts for anything above the review
   threshold.

## Retraining the model

```bash
docker compose exec backend python -m app.ml.generate_synthetic_data
docker compose exec backend python -m app.ml.train_model
```

The trained model, SHAP explainer, and feature scaler are saved to
`backend/app/ml/artifacts/`.
