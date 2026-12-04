
import os
import csv
import io
import sqlite3
import random

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from flask import (
    Flask, render_template, jsonify,
    request, Response
)

app = Flask(__name__)

DB_PATH = os.environ.get("DB_PATH", "energy.db")
TIMEZONE = ZoneInfo("Asia/Kolkata")


def now_ist():
    return datetime.now(TIMEZONE)


def connect_db():
    db = sqlite3.connect(DB_PATH, timeout=20)
    db.row_factory = sqlite3.Row
    return db


def initialize_db():
    with connect_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                rated_power REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'ON'
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id INTEGER,
                voltage REAL NOT NULL,
                current REAL NOT NULL,
                power REAL NOT NULL,
                energy REAL NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(device_id) REFERENCES devices(id)
            )
        """)

        count = db.execute(
            "SELECT COUNT(*) FROM devices"
        ).fetchone()[0]

        if count == 0:
            sample_devices = [
                ("Air Conditioner", "Cooling", 1500, "ON"),
                ("Refrigerator", "Kitchen", 250, "ON"),
                ("LED Lights", "Lighting", 100, "ON"),
                ("Computer", "Electronics", 300, "ON"),
                ("Washing Machine", "Appliance", 500, "OFF"),
                ("Water Heater", "Heating", 2000, "OFF")
            ]

            db.executemany("""
                INSERT INTO devices (name, category, rated_power, status)
                VALUES (?, ?, ?, ?)
            """, sample_devices)

        reading_count = db.execute(
            "SELECT COUNT(*) FROM readings"
        ).fetchone()[0]

        if reading_count == 0:
            devices = db.execute(
                "SELECT id, rated_power FROM devices"
            ).fetchall()

            now = now_ist()

            for hour in range(47, -1, -1):
                timestamp = now - timedelta(hours=hour)

                for device in devices:
                    power = random.uniform(
                        0.15, max(0.2, device["rated_power"] * 0.75)
                    )

                    voltage = random.uniform(218, 242)
                    current = power / voltage if voltage else 0

                    energy = power / 1000

                    db.execute("""
                        INSERT INTO readings
                        (device_id, voltage, current, power, energy, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        device["id"],
                        round(voltage, 2),
                        round(current, 3),
                        round(power, 2),
                        round(energy, 4),
                        timestamp.strftime("%Y-%m-%d %H:%M:%S")
                    ))


initialize_db()


def get_dashboard_data():
    with connect_db() as db:

        totals = db.execute("""
            SELECT
                COALESCE(AVG(voltage), 0) AS voltage,
                COALESCE(SUM(current), 0) AS current,
                COALESCE(SUM(power), 0) AS power,
                COALESCE(SUM(energy), 0) AS energy
            FROM readings
            WHERE created_at >= ?
        """, (
            (now_ist() - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S"),
        )).fetchone()

        today = now_ist().strftime("%Y-%m-%d")

        today_energy = db.execute("""
            SELECT COALESCE(SUM(energy), 0)
            FROM readings
            WHERE created_at LIKE ?
        """, (today + "%",)).fetchone()[0]

        devices = db.execute("""
            SELECT d.id, d.name, d.category, d.rated_power,
                   d.status,
                   COALESCE(SUM(r.energy), 0) AS energy
            FROM devices d
            LEFT JOIN readings r ON d.id = r.device_id
            GROUP BY d.id
            ORDER BY energy DESC
        """).fetchall()

        recent = db.execute("""
            SELECT r.voltage, r.current, r.power,
                   r.energy, r.created_at, d.name AS device
            FROM readings r
            LEFT JOIN devices d ON r.device_id = d.id
            ORDER BY r.id DESC
            LIMIT 48
        """).fetchall()

        daily = db.execute("""
            SELECT substr(created_at, 1, 10) AS day,
                   SUM(energy) AS energy
            FROM readings
            GROUP BY day
            ORDER BY day DESC
            LIMIT 7
        """).fetchall()

    total_energy = round(float(today_energy), 3)

    daily_values = [float(row["energy"]) for row in daily]

    if daily_values:
        average_daily = sum(daily_values) / len(daily_values)
    else:
        average_daily = 0

    predicted_month = round(average_daily * 30, 2)

    tariff = float(os.environ.get("ENERGY_TARIFF", "8"))

    estimated_bill = round(predicted_month * tariff, 2)

    anomalies = []

    for row in recent:
        if row["power"] > 1500:
            anomalies.append({
                "device": row["device"] or "Unknown",
                "power": round(row["power"], 2),
                "time": row["created_at"],
                "message": "High power usage detected"
            })

    return {
        "voltage": round(float(totals["voltage"]), 2),
        "current": round(float(totals["current"]), 2),
        "power": round(float(totals["power"]), 2),
        "today_energy": total_energy,
        "predicted_month": predicted_month,
        "estimated_bill": estimated_bill,
        "tariff": tariff,
        "devices": [dict(d) for d in devices],
        "readings": [dict(r) for r in recent],
        "anomalies": anomalies[:10]
    }


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/health")
def health():
    try:
        with connect_db() as db:
            db.execute("SELECT 1")

        return jsonify({
            "status": "healthy",
            "project": "Smart Energy Intelligence",
            "timezone": "Asia/Kolkata",
            "current_time": now_ist().strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        })
    except sqlite3.Error:
        return jsonify({"status": "unhealthy"}), 500


@app.route("/api/dashboard")
def dashboard():
    return jsonify(get_dashboard_data())


@app.route("/api/devices")
def get_devices():
    with connect_db() as db:
        rows = db.execute("""
            SELECT * FROM devices ORDER BY id
        """).fetchall()

    return jsonify([dict(row) for row in rows])


@app.route("/api/readings", methods=["POST"])
def add_reading():
    data = request.get_json(silent=True) or {}

    try:
        device_id = int(data.get("device_id"))
        voltage = float(data.get("voltage"))
        current = float(data.get("current"))
        power = float(data.get("power"))

        if not all(map(
            lambda value: value == value and abs(value) != float("inf"),
            [voltage, current, power]
        )):
            raise ValueError()

        if not (100 <= voltage <= 300):
            return jsonify({"error": "Voltage must be between 100 and 300"}), 400

        if not (0 <= current <= 100):
            return jsonify({"error": "Invalid current value"}), 400

        if not (0 <= power <= 20000):
            return jsonify({"error": "Invalid power value"}), 400

    except (ValueError, TypeError):
        return jsonify({"error": "Enter valid numeric readings"}), 400

    with connect_db() as db:
        device = db.execute(
            "SELECT id FROM devices WHERE id = ?",
            (device_id,)
        ).fetchone()

        if not device:
            return jsonify({"error": "Device not found"}), 404

        energy = power / 1000

        db.execute("""
            INSERT INTO readings
            (device_id, voltage, current, power, energy, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            device_id,
            voltage,
            current,
            power,
            energy,
            now_ist().strftime("%Y-%m-%d %H:%M:%S")
        ))

    return jsonify({
        "message": "Energy reading saved successfully",
        "energy_kwh": round(energy, 4)
    }), 201


@app.route("/api/device/<int:device_id>/status", methods=["POST"])
def update_device(device_id):
    data = request.get_json(silent=True) or {}
    status = str(data.get("status", "")).upper()

    if status not in ["ON", "OFF"]:
        return jsonify({"error": "Status must be ON or OFF"}), 400

    with connect_db() as db:
        cursor = db.execute("""
            UPDATE devices SET status = ? WHERE id = ?
        """, (status, device_id))

        if cursor.rowcount == 0:
            return jsonify({"error": "Device not found"}), 404

    return jsonify({"message": "Device status updated", "status": status})


@app.route("/api/export")
def export_csv():
    with connect_db() as db:
        rows = db.execute("""
            SELECT r.id, d.name, d.category,
                   r.voltage, r.current, r.power,
                   r.energy, r.created_at
            FROM readings r
            LEFT JOIN devices d ON d.id = r.device_id
            ORDER BY r.id DESC
        """).fetchall()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "ID", "Device", "Category", "Voltage (V)",
        "Current (A)", "Power (W)", "Energy (kWh)",
        "Time (IST)"
    ])

    for row in rows:
        writer.writerow(list(row))

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=energy-report.csv"
        }
    )


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
    )
