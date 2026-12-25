# RupeeBook

Personal expense, investment, and monthly budget tracker built with **Python (Flask)**, **SQLite**, **Bootstrap 5**, **JavaScript**, **jQuery**, and **Chart.js**.

**Live Demo:** [https://rupeebook.onrender.com](https://rupeebook.onrender.com)

> *Note: Hosted on Render's free tier, so the first load may take a few seconds to wake up.*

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
```
Open `http://127.0.0.1:5000`.

## Deployment Notes
Deployed as a Python Web Service on Render using `gunicorn app:app`. For persistent SQLite storage across redeploys/restarts, mount a persistent disk and set the `DB_PATH` environment variable.
