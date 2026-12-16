# Smart Autonomous Public Toilet Maintenance System Using IoT & AI

A full-stack autonomous public sanitation platform powered by **ESP32**, **MQTT / HTTP**, **FastAPI**, **SQLAlchemy (SQLite / PostgreSQL)**, **Scikit-learn AI**, and a real-time **React + Tailwind CSS + Recharts** web dashboard.

---

## Project Folder Structure

```text
smart-toilet-system/
├── backend/
│   ├── app/
│   │   ├── ai/                  # Pandas + Scikit-learn forecasting & IsolationForest anomalies
│   │   ├── automation/          # Safety interlocks, verified cleaning state machine & rules
│   │   ├── hardware/            # HardwareInterface, SimulationProvider & HardwareRelayProvider
│   │   ├── mqtt/                # Paho-MQTT client with graceful offline HTTP fallback
│   │   ├── routers/             # Modular FastAPI REST endpoints
│   │   ├── auth.py              # JWT authentication & admin authorization
│   │   ├── config.py            # Environment settings (SQLite / PostgreSQL)
│   │   ├── database.py          # SQLAlchemy engine & session factory
│   │   ├── main.py              # FastAPI app, lifespan, WebSocket /ws/live & simulator loop
│   │   ├── models.py            # ORM database schema
│   │   ├── realtime.py          # WebSocket ConnectionManager
│   │   ├── schemas.py           # Pydantic v2 schemas
│   │   └── seed.py              # 14-day realistic historical telemetry & user seeding
│   ├── tests/
│   │   └── test_system.py       # Automated integration & safety-interlock pytest suite
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                 # REST client & JWT token store
│   │   ├── components/          # Layout, LoginModal, MetricCard
│   │   └── pages/               # All 7 dashboard pages
│   ├── package.json
│   └── vite.config.js
├── firmware/
│   └── esp32_smart_toilet/
│       ├── esp32_smart_toilet.ino
│       └── config.example.h
├── docs/
│   ├── architecture.md
│   ├── circuit_diagram.md
│   ├── database_schema.md
│   ├── api_documentation.md
│   └── test_cases.md
├── sample_data/
│   ├── sample_sensor_readings.json
│   └── sample_mqtt_payloads.json
└── docker-compose.yml
```

---

## Quick Start (Local Development)

### 1. Start the FastAPI Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- API Docs (Swagger UI): `http://localhost:8000/docs`
- WebSocket Stream: `ws://localhost:8000/ws/live`
- Default Admin Credentials: **`admin`** / **`admin123`**

### 2. Start the React Dashboard
```bash
cd frontend
npm install
npm run dev
```
- Open **`http://localhost:5173`** in your browser.
- Vite automatically proxies `/api/*` and `/ws/*` to `http://127.0.0.1:8000`.

### 3. Run Automated Tests
```bash
cd backend
.venv/bin/pytest tests/test_system.py -v
```

---

## Simulation Mode vs. Real Hardware Mode
- By default, `esp32-unit-01` starts in **Simulation Mode** (`INITIAL_MODE=simulation`), streaming realistic occupancy, MQ-135 odor, HC-SR04 tank/dustbin, flow, and floor moisture readings every 2 seconds.
- Use the **Mode** toggle in the top header (or `POST /api/v1/devices/esp32-unit-01/mode`) after signing in as Admin to switch between **Simulation Mode** and **Real Hardware Mode**.
- In **Real Hardware Mode**, flash [`firmware/esp32_smart_toilet/esp32_smart_toilet.ino`](firmware/esp32_smart_toilet/esp32_smart_toilet.ino) onto an ESP32 DevKit V1 after copying `config.example.h` to `config.h` with your Wi-Fi and server IP.

---

## Core Safety & Automation Guarantees
1. **Occupancy Interlock**: Never activates the DC water pump or cleaning cycle when PIR or IR counters detect a person inside; aborts mid-cycle if someone enters.
2. **Dual-Sensor Wash Verification**: A cleaning cycle transitions `Pending -> In Progress -> Completed` only when both **YF-S201 flow rate (>= 0.5 L/min)** and **floor moisture delta (+12% or >= 35%)** verify wash coverage; otherwise it marks the cycle **Failed** and raises a `cleaning_failure` alert.
3. **Low-Water Lock**: Disables water-dependent cleaning when tank level drops below threshold (`20%`).
4. **Emergency Stop**: Immediately cuts power to pump, exhaust fan, and dispenser servo and locks automation until explicitly reset by an administrator.

---

## Documentation Index
- [System Architecture](docs/architecture.md)
- [Circuit Diagram & ESP32 GPIO Pin Table](docs/circuit_diagram.md)
- [Database Schema & PostgreSQL Migration](docs/database_schema.md)
- [API, WebSocket & MQTT Reference](docs/api_documentation.md)
- [Test Cases & Expected Outputs](docs/test_cases.md)

---

## Security Note
The default admin credentials (`admin` / `admin123`), `JWT_SECRET_KEY` in `backend/app/config.py`, and database password in `docker-compose.yml` are provided strictly for local demo and development use only. They **must** be changed (via `.env` or environment variables) before any real or production deployment.

