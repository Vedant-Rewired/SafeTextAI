import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for

from risk_engine import analyze_message
from explanation import generate_explanation

app = Flask(__name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_DIR = os.path.join(BASE_DIR, "database")
DB_PATH = os.path.join(DB_DIR, "database.db")


def get_db_connection():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Creates SQLite tables if they don't exist yet."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analyses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id TEXT,
            message TEXT NOT NULL,
            category TEXT NOT NULL,
            confidence REAL,
            risk_score INTEGER NOT NULL,
            risk_level TEXT NOT NULL,
            sender_status TEXT,
            reasons TEXT,
            recommendation TEXT,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message TEXT NOT NULL,
            predicted_category TEXT,
            actual_category TEXT NOT NULL,
            notes TEXT,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# Ensure tables exist even when started with gunicorn in production
init_db()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["GET", "POST"])
def analyze():
    if request.method == "POST":
        sender_id = request.form.get("sender_id", "").strip()
        message = request.form.get("message", "").strip()

        if not message:
            return render_template(
                "analyzer.html",
                error="Please enter a message to analyze."
            )

        # Run ML + Rules + Official Bank Sender Verification
        result = analyze_message(message, sender_id)
        expl = generate_explanation(result)

        result["reasons"] = expl["reasons"]
        result["recommendation"] = expl["recommendation"]
        result["created_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Save to SQLite database
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO analyses (
                sender_id, message, category, confidence,
                risk_score, risk_level, sender_status,
                reasons, recommendation, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            result["sender_id"],
            result["message"],
            result["category"],
            result["confidence"],
            result["risk_score"],
            result["risk_level"],
            result["sender_check"]["status"],
            "||".join(result["reasons"]),
            result["recommendation"],
            result["created_at"],
        ))
        record_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return redirect(url_for("result", record_id=record_id))

    return render_template("analyzer.html")


@app.route("/result/<int:record_id>")
def result(record_id):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM analyses WHERE id = ?", (record_id,)).fetchone()
    conn.close()

    if row is None:
        return redirect(url_for("analyze"))

    reasons = row["reasons"].split("||") if row["reasons"] else []
    return render_template("result.html", item=row, reasons=reasons)


@app.route("/history")
def history():
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM analyses ORDER BY id DESC LIMIT 50"
    ).fetchall()
    conn.close()
    return render_template("history.html", records=rows)


@app.route("/report", methods=["GET", "POST"])
def report():
    success = None
    if request.method == "POST":
        message = request.form.get("message", "").strip()
        predicted_category = request.form.get("predicted_category", "").strip()
        actual_category = request.form.get("actual_category", "").strip()
        notes = request.form.get("notes", "").strip()

        if message and actual_category:
            conn = get_db_connection()
            conn.execute("""
                INSERT INTO reports (message, predicted_category, actual_category, notes, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                message,
                predicted_category,
                actual_category,
                notes,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))
            conn.commit()
            conn.close()
            success = "Thank you! Your report has been saved for model improvement."

    prefill_msg = request.args.get("message", "")
    prefill_pred = request.args.get("predicted", "")
    return render_template(
        "report.html",
        success=success,
        prefill_msg=prefill_msg,
        prefill_pred=prefill_pred
    )


@app.route("/statistics")
def statistics():
    conn = get_db_connection()
    total = conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
    counts = {"Safe": 0, "Spam": 0, "Fraud": 0, "Phishing": 0}

    rows = conn.execute(
        "SELECT category, COUNT(*) as cnt FROM analyses GROUP BY category"
    ).fetchall()
    conn.close()

    for r in rows:
        if r["category"] in counts:
            counts[r["category"]] = r["cnt"]

    return render_template("statistics.html", total=total, counts=counts)


@app.route("/admin")
def admin():
    conn = get_db_connection()
    total_scans = conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
    total_reports = conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0]

    counts = {"Safe": 0, "Spam": 0, "Fraud": 0, "Phishing": 0}
    rows = conn.execute(
        "SELECT category, COUNT(*) as cnt FROM analyses GROUP BY category"
    ).fetchall()
    for r in rows:
        if r["category"] in counts:
            counts[r["category"]] = r["cnt"]

    recent_reports = conn.execute(
        "SELECT * FROM reports ORDER BY id DESC LIMIT 20"
    ).fetchall()
    conn.close()

    return render_template(
        "admin.html",
        total_scans=total_scans,
        total_reports=total_reports,
        counts=counts,
        reports=recent_reports
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)