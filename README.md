# Food Demand Prediction and Waste Management System

![Status](https://img.shields.io/badge/Status-Research%20Prototype-blue) ![Python](https://img.shields.io/badge/Tech-Python-informational) ![Django](https://img.shields.io/badge/Tech-Django-informational) ![Machine Learning](https://img.shields.io/badge/Tech-Machine%20Learning-informational) ![scikit-learn](https://img.shields.io/badge/Tech-scikit-learn-informational)

[Repository](https://github.com/Akshay-M-Gupta/-Food-Demand-Prediction-and-Waste-Management-) · [Live Demo](https://foodwise-demand-planner.onrender.com/) · [Issues](https://github.com/Akshay-M-Gupta/-Food-Demand-Prediction-and-Waste-Management-/issues) · [Developer](https://github.com/Akshay-M-Gupta)
**FoodWise** — A research-oriented Django application for predicting daily canteen meal demand and evaluating surplus and shortages.

**Developer:** Akshay Gupta  
**Project type:** B.Tech Computer Engineering research prototype

## Step-by-Step Walkthrough & Live Outputs

### Step 1 — Canteen Operations Dashboard & Historical Chart
Displays aggregate meal KPIs across 365 daily records (`62,201` meals prepared, `11,758` surplus meals, `18.9%` surplus rate, `2,505` unserved demand) and a 14-day demand vs. preparation chart.

![FoodWise Operations Dashboard](docs/screenshots/01-dashboard.png)

### Step 2 — Meal Demand Forecast Output
Submitting a sample forecast (`2026-12-28`, `240` expected visitors, `Event: checked`) returns an estimated demand of **`234 meals`** using the selected Linear regression model.

![FoodWise Meal Demand Forecast](docs/screenshots/02-forecast.png)

### Step 3 — Chronological Model Evaluation Comparison
Compares Historical mean, Linear regression (`Test MAE: 9.99`, `RMSE: 12.91`, `R²: 0.935`), and Random forest across chronological train/validation/test splits.

![FoodWise Model Evaluation Table](docs/screenshots/03-evaluation.png)

## Problem statement

Canteens often rely on experience or fixed preparation quantities despite changes in expected attendance, holidays and campus events. Overproduction creates surplus meals, while underproduction leaves customer demand unmet. FoodWise explores whether forecasting with pre-service information can improve preparation planning.

## Solution

1. Record daily aggregate meal preparation, service and unserved demand.
2. Validate and chronologically sort historical CSV data.
3. Compare a historical-mean baseline with Linear Regression and Random Forest.
4. Select the model using validation MAE, evaluate on a later holdout period, and refit the selected model for future forecasts.
5. Enter a future date, expected attendance, holiday and event flags to estimate meal demand.
6. Inspect historical surplus, unmet demand and simulated preparation outcomes separately.

## Features

- Responsive Bootstrap dashboard with local fallback styling.
- Historical meal count KPIs and demand/preparation chart with accessible data table.
- Validated CSV upload; isolated server-side session data; restore synthetic demo.
- Date-aware demand forecasting with nonnegative whole-meal outputs.
- Chronological evaluation, baseline comparison, MAE, RMSE, R², surplus and shortage simulation.
- Reproducible synthetic dataset; no API key, external ML service or pretrained model download.
- Django CSRF protection, environment-driven production configuration, PostgreSQL option, and automated CI tests.

## Architecture

```mermaid
flowchart LR
    A[Historical CSV or demo data] --> B[CSV validation]
    B --> C[Chronological split]
    C --> D[Model comparison]
    D --> E[Validation selection]
    E --> F[Holdout evaluation]
    E --> G[Refit on full history]
    H[Future attendance and calendar] --> G
    G --> I[Demand forecast]
    F --> J[Django dashboard]
    I --> J
```

| Layer | Technology |
| --- | --- |
| Backend and templates | Python 3.12, Django 5.2 |
| Frontend | Bootstrap 5, HTML, CSS |
| Machine learning | NumPy, scikit-learn |
| Database | SQLite for local/demo; PostgreSQL via DATABASE_URL |
| Hosting | Gunicorn, WhiteNoise, Render blueprint |
| Quality | Django TestCase, GitHub Actions |

## Quick start

Python 3.12 is recommended. From the repository root:

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell (instead of the previous command)
# .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/. The initial dashboard loads the bundled synthetic dataset automatically. No login is required for the demonstration. This is a single-canteen prototype, not a multi-tenant production service.

## CSV data contract

Use the downloadable sample template. One record represents one operating day; all quantities are integer meal counts.

| Column | Meaning |
| --- | --- |
| date | ISO date (YYYY-MM-DD), unique |
| expected_visitors | Attendance forecast known before preparation; not actual attendance |
| holiday | 0 or 1 |
| event | 0 or 1 |
| prepared | Meals prepared |
| served | Meals served, no greater than prepared |
| unserved | Observed unmet meal requests; positive only when prepared stock was exhausted |

The target is **served + unserved**, not prepared or served alone. In a real canteen, unmet demand may be undercounted if visitors leave without reporting a request. Rows must be valid UTF-8, 60–1,500 dates, at most 1 MB. Do not upload personally identifiable information.

## Research methodology

**Research question:** Can pre-service attendance and calendar features outperform a historical-mean baseline at forecasting daily canteen demand?

**Hypothesis:** Attendance and calendar-aware models will produce lower forecast errors than the mean baseline on unseen later dates. The outcome is tested rather than assumed.

- Features: expected visitors, holiday indicator, event indicator, weekday and month.
- Target: observed demand in meals (served plus recorded unserved requests).
- Chronological split: first 60% training, next 20% model selection, final 20% held-out evaluation.
- Models: historical mean, ordinary least squares, and seeded Random Forest (80 trees, minimum leaf size 4).
- Selection criterion: minimum validation MAE; no tuning on the final test period.
- Before test evaluation, each model is refit using the first 80% of records.
- For prospective prediction, the validation-selected algorithm is fit using the full available history.
- Predictions are rounded and clipped to nonnegative integers before evaluation.
- MAE and RMSE are expressed in meals. R² describes fit relative to a mean predictor on the test data; it may be negative and is undefined for constant demand.
- Simulated surplus = max(predicted preparation − observed demand, 0); simulated shortage = max(observed demand − predicted preparation, 0).

### Reproducible demonstration results

The bundled dataset contains **365 synthetic daily records**, generated with seed 42 using artificial attendance patterns and demand noise. It is not data from Silver Oak University, a restaurant, or another real institution.

Training: 219 days · Validation: 73 days · Test: 73 days (from 2025-10-20).

| Model | Validation MAE | Test MAE | Test RMSE | Test R² | Simulated surplus | Simulated shortage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Historical mean | 41.66 | 39.41 | 50.76 | -0.000 | 1,441 | 1,436 |
| Linear Regression (selected) | 10.36 | 9.99 | 12.91 | 0.935 | 323 | 406 |
| Random Forest | 11.10 | 10.55 | 12.73 | 0.937 | 389 | 381 |

Synthetic historical preparation on the same test period produced 2,370 surplus and 383 unserved meals. The selected model reduces simulated surplus but increases simulated shortages versus historical preparation (406 vs 383). This trade-off matters: lower forecasting error is not automatically proof of better operations.

**These results validate the software workflow only, not real-world effectiveness.** No field study, measured waste reduction or actual operational savings are claimed.

Reproduce:

```bash
python scripts/generate_demo.py
python scripts/evaluate.py
```

The measured output is stored in [docs/synthetic-evaluation.json](docs/synthetic-evaluation.json).

### Research background and further validation

Rodrigues, M., Miguéis, V., Freitas, S., & Machado, T. (2024). *Machine learning models for short-term demand forecasting in food catering services: A solution to reduce food waste*. Journal of Cleaner Production, 435, 140265. https://doi.org/10.1016/j.jclepro.2023.140265

This project is independently implemented and inspired by the problem and evaluation approach in that research; it does not reproduce their dataset or claim their results.

For a real pilot, obtain permission from a canteen manager, capture aggregate records and unserved requests consistently, register forecast inputs before preparation, perform chronological rolling evaluation and compare surplus and shortage against the existing decision process. Report uncertainty and operational trade-offs. Avoid collecting names, contact details or other personal data.

## Testing

```bash
python manage.py check
python manage.py collectstatic --noinput
python manage.py test -v 2
```

Tests cover CSV validation, chronological split and selection, exclusion of outcome fields from inputs, nonnegative forecasts, dashboard response, file download, session isolation, reset, forecast form validation, POST-only endpoints and CSRF. GitHub Actions is configured to run these checks automatically.

## Deployment

The included `render.yaml` is a free-tier-oriented blueprint for a single web service. Free plan availability and quotas are subject to the host's policies.

1. Push the repository to GitHub.
2. Create a Render Blueprint from the repository and review the proposed resources.
3. Use the generated secret key and `DJANGO_DEBUG=false`. The Render hostname is accepted automatically.
4. Build installs dependencies and collects static assets. Startup migrates the database and launches Gunicorn.
5. For durable history/session storage, configure a managed PostgreSQL database with `DATABASE_URL`. This may require a paid service.

SQLite on ephemeral free hosting is suitable for a synthetic demo only; uploads disappear on service restart or redeployment. The hosting configuration is provided but no hosted service has been provisioned. For local environment variables, see `.env.example`; export the values in your shell (Django does not automatically load it).

## Project structure

```text
foodwise/                  Django configuration and routes
planner/
  dataset.py               CSV schema and validation
  forecasting.py           Features, training, evaluation and prediction
  forms.py                 Input validation
  views.py                 Dashboard and session handling
  templates/planner/       Dashboard template
  static/planner/          Local responsive styling
  tests.py                 Automated functional and ML tests
data/                      Clearly labelled synthetic data
scripts/                   Reproducible data and evaluation commands
docs/                      Evaluation artifacts and research notes
.github/workflows/         Continuous integration
render.yaml                Deployment configuration
```

## Limitations

- Synthetic demo patterns are designed for experimentation, not representative sampling.
- Predictions depend on reliable attendance estimates and measured unserved demand.
- Calendar features are basic; menu, weather, prices and semester schedules are not modeled.
- One chronological holdout is not enough to establish generalization; rolling-window evaluation and real data are future work.
- The dashboard is an unauthenticated research/demo tool with session-isolated uploads, not a production service. Add authentication, rate limiting, access controls, retention management and multi-canteen permissions before any real deployment.
- Models are trained in-process on bounded datasets, with a small in-memory result cache. Expired session records should be removed periodically with `python manage.py clearsessions`.
- Surplus meals are a proxy for potential waste, not measured discarded food. No food safety or nutritional recommendations are made.

## Developer

Akshay Gupta — B.Tech Computer Engineering Developer.  
GitHub: https://github.com/Akshay-M-Gupta

## Research use cases and reproducibility

FoodWise is a food demand forecasting and canteen waste management prototype for students exploring applied machine learning, sustainable food preparation and data-driven inventory planning. Its synthetic sample data is for demonstration, not evidence of real-world waste reduction.

Start with the [sample dataset](data/), [research and evaluation artifacts](docs/) and [reproducibility scripts](scripts/). Follow the quick start and testing instructions above to reproduce the experiments.

## Feedback

[Report a reproducibility issue or suggest a research extension](https://github.com/Akshay-M-Gupta/-Food-Demand-Prediction-and-Waste-Management-/issues). Include the dataset schema, command, expected result and relevant error without uploading private data.
