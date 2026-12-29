# FoodWise — Food Demand Prediction, Inventory & Waste Management

**Live Application:** [https://foodwise-demand-planner.onrender.com/](https://foodwise-demand-planner.onrender.com/)  
**GitHub Repository:** [Akshay-M-Gupta/FoodWise](https://github.com/Akshay-M-Gupta/-Food-Demand-Prediction-and-Waste-Management-)  
**Development Level:** Research-Based Functional MVP  
**Developer:** Akshay Gupta

---

## Project Objectives
FoodWise is a Django and scikit-learn operations platform combining **chronological meal demand forecasting** (trained on 2,030 real-world meal order records) with a **canteen inventory, recipe planning, and leftover vs. confirmed waste ledger**.

---

## Working Features
- **Try Live Demo (No Registration) & Manager Auth:** Instant isolated demo workspace (auto-expires after 2h inactivity) with **Reset Demo**, plus optional Canteen Manager registration and sign-in.
- **Chronological Demand Forecasting & 7-Day Projection:** Forecasts weekly order volume and recommended daily prep quantities with uncertainty bounds (`± test MAE`) and Explainable AI feature drivers.
- **Recipe-Based Ingredient Planning:** Maps forecasted meal quantities to `MenuItem` recipes (`RecipeItem`) and checks current `Ingredient` stock to flag shortfalls and estimated purchase costs.
- **Food Management & Leftover vs. Confirmed Waste Tracking:**
  - Create, edit, filter, search, and import/export daily preparation logs (`expected_attendance`, `actual_attendance`, `prepared_meals`, `consumed_meals`, `discarded_meals`, `cost_per_meal`).
  - Explicitly distinguishes **Leftover Meals (`prepared − consumed`)** from **Confirmed Discarded Meals**, verifying exact calculations (e.g., `200 prepared, 150 consumed, ₹40/meal → 50 leftover, ₹2,000.00, 25.0%`) across DB, dashboard, CSV, and PDF exports.
- **Inventory Management:** Tracks ingredient units, stock levels, low-stock alerts, expiry dates, purchase/consumption/adjustment movements, and atomic `CheckConstraint(current_stock >= 0)` preventing negative inventory.
- **Downloadable Reports & Technical Pages:** CSV (`/export.csv`), PDF (`/report.pdf`), sample import CSV (`/sample.csv`), Dataset Explorer (`/dataset/`), How It Works & API Docs (`/methodology/`, `/api/v1/models`, `/api/v1/forecast`, `/health/`).

---

## Dataset Source, License & Preprocessing
- **Dataset:** Food Demand Forecasting (Meal Delivery Historical Orders) — [Analytics Vidhya / Genpact Dataset Mirror](https://github.com/devarti19/Food-Demand-Forecasting)
- **License:** Open Database License (`ODbL`)
- **Record Counts:** `456,548` original → `2,030` chronological records across `145` weeks (`1,218` train Weeks `1–87` / `406` validation Weeks `88–116` / `406` test Weeks `117–145`).
- **Scope Honesty:** Represents historical meal order demand (`num_orders`), **not** measured kitchen plate waste. Because the training dataset does not include public holiday or weather labels, the ML forecaster does not claim holiday-trained features. Canteen waste and inventory records live in a separate demonstration operations database.

---

## Verified Chronological Evaluation (`docs/evaluation.json`)
| Model | Validation MAE | Test MAE | Test RMSE | Test R² |
| :--- | :---: | :---: | :---: | :---: |
| Historical mean baseline | 389.50 | 421.53 | 676.22 | -0.000 |
| Linear regression | 310.67 | 303.21 | 425.52 | 0.604 |
| Random forest | 170.06 | 131.95 | 226.53 | 0.888 |
| **Gradient boosting** *(Selected)* | **147.29** | **133.10** | **215.78** | **0.898** |

---

## Local Setup & Testing
```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py test -v 2
python manage.py collectstatic --noinput
```
**Environment Variables:** `DJANGO_DEBUG`, `DJANGO_SECRET_KEY`, `DATABASE_URL` *(optional; defaults to SQLite)*, `ALLOWED_HOSTS`.

---

## Live Screenshots
![FoodWise Operations Dashboard](docs/screenshots/01-dashboard.png)
![FoodWise Demand Forecast & Recipe Plan](docs/screenshots/02-forecast.png)
![FoodWise Mobile View](docs/screenshots/03-mobile.png)

---

## Limitations
- ML model forecasts order volume (`num_orders`) from delivery center/meal metadata rather than campus-specific weather or exam schedules.
- Demonstration canteen inventory and prep logs are isolated fictional operational records.
