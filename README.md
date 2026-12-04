
# Smart Energy Intelligence ⚡

An advanced educational energy monitoring and analytics platform.

## Features

- Energy monitoring dashboard
- Voltage, current and power readings
- kWh energy calculations
- Historical consumption charts
- Monthly energy prediction
- Electricity bill estimation in INR
- Device management
- High-power usage alerts
- Manual sensor reading input
- CSV report export
- REST API
- SQLite database
- IST timestamps
- Responsive mobile and laptop interface

## Technology Stack

- Python
- Flask
- SQLite
- HTML5
- CSS3
- JavaScript
- Chart.js

## Installation

Install dependencies:

    pip install -r requirements.txt

Run application:

    python app.py

Open:

    http://127.0.0.1:5000

## Render Deployment

Build Command:

    pip install -r requirements.txt

Start Command:

    gunicorn app:app

## Environment Variables

DB_PATH = energy.db

ENERGY_TARIFF = 8

## API Endpoints

GET /health

GET /api/dashboard

GET /api/devices

POST /api/readings

POST /api/device/1/status

GET /api/export

## Energy Calculation

Energy (kWh) = Power (W) × Time (hours) / 1000

For one-hour readings:

Energy (kWh) = Power (W) / 1000

## Prediction

Monthly energy prediction uses the average of
available daily energy totals multiplied by 30.

Estimated bill = Predicted kWh × Electricity tariff.

## Important

This is an educational simulation.

It does not connect to actual electricity meters.
It does not control physical electrical devices.
Predictions are estimates, not guaranteed bills.

Use a persistent database for production deployment.
