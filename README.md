# RupeeBook

Personal expense, investment, and monthly budget tracker built with Flask, SQLite, Bootstrap 5, JavaScript, jQuery, and Chart.js.

## Features
- Add, edit, filter, search, and delete income, expense, and investment transactions
- Per-month category budgets with live totals and over-budget alerts
- Interactive category spending/investment doughnut chart
- Filtered CSV export (`/api/export`)

## Run Locally
```bash
python -m venv venv
# Windows: venv\Scripts\activate
# Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
python app.py