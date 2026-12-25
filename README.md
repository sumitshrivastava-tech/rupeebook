# RupeeBook

Personal expense, investment, and monthly budget tracker built with **Python (Flask)**, **SQLite**, **Bootstrap 5**, **JavaScript**, **jQuery**, and **Chart.js**.

## Features
- **Full CRUD Transactions:** Add, edit, filter (by month, type, category), live-search, and delete income, expense, and investment entries.
- **Per-Month Budgets & Alerts:** Configure category-wise monthly budgets with live totals and over-budget alerts.
- **Visual Analytics:** Interactive doughnut chart summarizing monthly spending and investments by category.
- **CSV Export:** Download filtered transaction reports (`/api/export`).

## Tech Stack
- **Backend:** Python, Flask, Gunicorn, SQLite (`sqlite3`)
- **Frontend:** HTML5, CSS3, Bootstrap 5, JavaScript (`fetch`), jQuery, Chart.js

## Run Locally
```bash
python -m venv venv
# Windows (PowerShell):
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
python app.py
