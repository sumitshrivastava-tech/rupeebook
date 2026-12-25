import csv
import io
import os
import sqlite3
from datetime import date
from flask import Flask, Response, jsonify, render_template, request

app = Flask(__name__)
DB_PATH = os.environ.get("DB_PATH", "database.db")


def get_db():
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            monthly_budget REAL NOT NULL DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS monthly_budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT NOT NULL,
            category_id INTEGER NOT NULL,
            budget_amount REAL NOT NULL CHECK(budget_amount >= 0),
            UNIQUE(month, category_id),
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount > 0),
            type TEXT NOT NULL CHECK(type IN ('income', 'expense', 'investment')),
            category_id INTEGER,
            tx_date TEXT NOT NULL,
            notes TEXT,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)

    # Migrate legacy transactions table if it still blocks 'investment'
    tx_sql_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'transactions'"
    ).fetchone()
    if tx_sql_row and tx_sql_row["sql"] and "'investment'" not in tx_sql_row["sql"]:
        cursor.execute("ALTER TABLE transactions RENAME TO transactions_old")
        cursor.execute("""
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                type TEXT NOT NULL CHECK(type IN ('income', 'expense', 'investment')),
                category_id INTEGER,
                tx_date TEXT NOT NULL,
                notes TEXT,
                FOREIGN KEY (category_id) REFERENCES categories(id)
            )
        """)
        cursor.execute("""
            INSERT INTO transactions (id, title, amount, type, category_id, tx_date, notes)
            SELECT id, title, amount, type, category_id, tx_date, notes
            FROM transactions_old
        """)
        cursor.execute("DROP TABLE transactions_old")

    default_categories = [
        ("Food", 5000),
        ("Transport", 2000),
        ("Rent", 10000),
        ("Utilities", 2500),
        ("Shopping", 3000),
        ("Entertainment", 1500),
        ("Investments", 5000),
        ("Salary", 0),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO categories (name, monthly_budget) VALUES (?, ?)",
        default_categories,
    )
    conn.commit()
    conn.close()


@app.route("/")
def index():
    return render_template("index.html", current_month=date.today().strftime("%Y-%m"))


@app.route("/api/categories", methods=["GET"])
def get_categories():
    conn = get_db()
    rows = conn.execute("SELECT id, name, monthly_budget FROM categories ORDER BY name").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/budgets", methods=["GET"])
def get_budgets():
    month = request.args.get("month", "").strip() or date.today().strftime("%Y-%m")
    conn = get_db()
    rows = conn.execute(
        """
        SELECT
            c.id AS category_id,
            c.name AS category_name,
            COALESCE(mb.budget_amount, c.monthly_budget, 0) AS budget_amount,
            COALESCE(SUM(
                CASE
                    WHEN c.name = 'Investments' AND t.type = 'investment' THEN t.amount
                    WHEN c.name != 'Investments' AND t.type = 'expense' THEN t.amount
                    ELSE 0
                END
            ), 0) AS spent
        FROM categories c
        LEFT JOIN monthly_budgets mb
            ON mb.category_id = c.id AND mb.month = ?
        LEFT JOIN transactions t
            ON t.category_id = c.id AND strftime('%Y-%m', t.tx_date) = ?
        WHERE c.name != 'Salary'
        GROUP BY c.id, c.name, mb.budget_amount, c.monthly_budget
        ORDER BY c.name
        """,
        (month, month),
    ).fetchall()
    conn.close()
    return jsonify({"month": month, "budgets": [dict(r) for r in rows]})


@app.route("/api/budgets", methods=["POST"])
def save_budgets():
    data = request.get_json(silent=True) or {}
    month = str(data.get("month", "")).strip()
    items = data.get("budgets", [])

    if not month or not isinstance(items, list):
        return jsonify({"error": "Invalid budget payload."}), 400

    conn = get_db()
    for item in items:
        cat_id = item.get("category_id")
        try:
            amt = float(item.get("budget_amount", 0))
        except (TypeError, ValueError):
            conn.close()
            return jsonify({"error": "Budget amounts must be valid numbers."}), 400
        if amt < 0 or not str(cat_id).isdigit():
            continue
        conn.execute(
            """
            INSERT INTO monthly_budgets (month, category_id, budget_amount)
            VALUES (?, ?, ?)
            ON CONFLICT(month, category_id)
            DO UPDATE SET budget_amount = excluded.budget_amount
            """,
            (month, int(cat_id), amt),
        )
    conn.commit()
    conn.close()
    return jsonify({"message": "Monthly budgets saved."})


@app.route("/api/transactions", methods=["GET"])
def get_transactions():
    month = request.args.get("month", "").strip()
    tx_type = request.args.get("type", "").strip()
    category_id = request.args.get("category_id", "").strip()

    query = """
        SELECT t.id, t.title, t.amount, t.type, t.category_id,
               COALESCE(c.name, 'Uncategorized') AS category_name,
               t.tx_date, COALESCE(t.notes, '') AS notes
        FROM transactions t
        LEFT JOIN categories c ON t.category_id = c.id
        WHERE 1=1
    """
    params = []

    if month:
        query += " AND strftime('%Y-%m', t.tx_date) = ?"
        params.append(month)
    if tx_type in ("income", "expense", "investment"):
        query += " AND t.type = ?"
        params.append(tx_type)
    if category_id.isdigit():
        query += " AND t.category_id = ?"
        params.append(int(category_id))

    query += " ORDER BY t.tx_date DESC, t.id DESC"

    conn = get_db()
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/transactions", methods=["POST"])
def add_transaction():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    tx_type = str(data.get("type", "")).strip()
    tx_date = str(data.get("tx_date", "")).strip()
    notes = str(data.get("notes", "")).strip()
    category_id = data.get("category_id")

    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Amount must be a valid number."}), 400

    if not title or amount <= 0 or tx_type not in ("income", "expense", "investment") or not tx_date:
        return jsonify({"error": "Please fill in title, positive amount, type, and date."}), 400

    cat_id_val = int(category_id) if str(category_id).isdigit() else None

    conn = get_db()
    cursor = conn.execute(
        """
        INSERT INTO transactions (title, amount, type, category_id, tx_date, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (title, amount, tx_type, cat_id_val, tx_date, notes),
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return jsonify({"id": new_id, "message": "Transaction added."}), 201


@app.route("/api/transactions/<int:tx_id>", methods=["PUT"])
def update_transaction(tx_id):
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    tx_type = str(data.get("type", "")).strip()
    tx_date = str(data.get("tx_date", "")).strip()
    notes = str(data.get("notes", "")).strip()
    category_id = data.get("category_id")

    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Amount must be a valid number."}), 400

    if not title or amount <= 0 or tx_type not in ("income", "expense", "investment") or not tx_date:
        return jsonify({"error": "Please fill in title, positive amount, type, and date."}), 400

    cat_id_val = int(category_id) if str(category_id).isdigit() else None

    conn = get_db()
    cursor = conn.execute(
        """
        UPDATE transactions
        SET title = ?, amount = ?, type = ?, category_id = ?, tx_date = ?, notes = ?
        WHERE id = ?
        """,
        (title, amount, tx_type, cat_id_val, tx_date, notes, tx_id),
    )
    conn.commit()
    conn.close()
    if cursor.rowcount == 0:
        return jsonify({"error": "Transaction not found."}), 404
    return jsonify({"message": "Transaction updated."})


@app.route("/api/transactions/<int:tx_id>", methods=["DELETE"])
def delete_transaction(tx_id):
    conn = get_db()
    cursor = conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
    conn.commit()
    conn.close()
    if cursor.rowcount == 0:
        return jsonify({"error": "Transaction not found."}), 404
    return jsonify({"message": "Transaction deleted."})


@app.route("/api/summary", methods=["GET"])
def get_summary():
    month = request.args.get("month", "").strip() or date.today().strftime("%Y-%m")

    conn = get_db()

    totals = conn.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0) AS total_income,
            COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0) AS total_expense,
            COALESCE(SUM(CASE WHEN type = 'investment' THEN amount ELSE 0 END), 0) AS total_investment
        FROM transactions
        WHERE strftime('%Y-%m', tx_date) = ?
        """,
        (month,),
    ).fetchone()

    cat_rows = conn.execute(
        """
        SELECT
            c.id AS category_id,
            c.name AS category,
            COALESCE(mb.budget_amount, c.monthly_budget, 0) AS monthly_budget,
            COALESCE(SUM(CASE WHEN t.type = 'expense' THEN t.amount ELSE 0 END), 0) AS spent,
            COALESCE(SUM(CASE WHEN t.type = 'investment' THEN t.amount ELSE 0 END), 0) AS invested
        FROM categories c
        LEFT JOIN monthly_budgets mb
            ON mb.category_id = c.id AND mb.month = ?
        LEFT JOIN transactions t
            ON t.category_id = c.id AND strftime('%Y-%m', t.tx_date) = ?
        GROUP BY c.id, c.name, mb.budget_amount, c.monthly_budget
        HAVING spent > 0 OR invested > 0 OR monthly_budget > 0
        ORDER BY spent DESC
        """,
        (month, month),
    ).fetchall()

    conn.close()

    total_income = round(totals["total_income"], 2)
    total_expense = round(totals["total_expense"], 2)
    total_investment = round(totals["total_investment"], 2)
    categories = [dict(r) for r in cat_rows]

    alerts = [
        {
            "category": c["category"],
            "spent": round(c["spent"], 2),
            "budget": round(c["monthly_budget"], 2),
        }
        for c in categories
        if c["monthly_budget"] > 0 and c["spent"] > c["monthly_budget"]
    ]

    return jsonify({
        "total_income": total_income,
        "total_expense": total_expense,
        "total_investment": total_investment,
        "balance": round(total_income - total_expense - total_investment, 2),
        "categories": categories,
        "alerts": alerts,
    })


@app.route("/api/export", methods=["GET"])
def export_csv():
    month = request.args.get("month", "").strip()
    tx_type = request.args.get("type", "").strip()
    category_id = request.args.get("category_id", "").strip()

    query = """
        SELECT t.id, t.tx_date, t.title, t.type,
               COALESCE(c.name, 'Uncategorized') AS category,
               t.amount, COALESCE(t.notes, '') AS notes
        FROM transactions t
        LEFT JOIN categories c ON t.category_id = c.id
        WHERE 1=1
    """
    params = []

    if month:
        query += " AND strftime('%Y-%m', t.tx_date) = ?"
        params.append(month)
    if tx_type in ("income", "expense", "investment"):
        query += " AND t.type = ?"
        params.append(tx_type)
    if category_id.isdigit():
        query += " AND t.category_id = ?"
        params.append(int(category_id))

    query += " ORDER BY t.tx_date DESC, t.id DESC"

    conn = get_db()
    rows = conn.execute(query, params).fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Date", "Title", "Type", "Category", "Amount", "Notes"])
    for r in rows:
        writer.writerow([r["id"], r["tx_date"], r["title"], r["type"], r["category"], r["amount"], r["notes"]])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=rupeebook_{month or 'all'}.csv"},
    )


init_db()

if __name__ == "__main__":
    app.run(debug=True)