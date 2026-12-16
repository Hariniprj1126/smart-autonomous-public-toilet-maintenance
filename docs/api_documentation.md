# API, WebSocket & MQTT Documentation

Base REST URL: `http://localhost:8000/api/v1`

Interactive Swagger / OpenAPI Docs: `http://localhost:8000/docs`

## Authentication
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/login` | Public | Returns JWT Bearer token (`admin` / `admin123`) |
| `GET` | `/auth/me` | Bearer | Returns authenticated administrator profile |

## Dashboard & Telemetry
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/dashboard/overview` | Public | Aggregated KPIs, latest reading, cleaning status, active alerts |
| `POST` | `/sensors/telemetry` | Public | HTTP telemetry ingestion from ESP32 or testing tools |
| `GET` | `/sensors/latest` | Public | Most recent telemetry reading |
| `GET` | `/sensors/history?limit=60` | Public | Historical telemetry series for live charts |

## Cleaning & Automation
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/cleaning/trigger` | Admin | Triggers verified cleaning cycle (409 if occupied/low-water/E-stop) |
| `GET` | `/cleaning/history` | Public | Cleaning cycle logs with flow & moisture verification flags |

## Analytics, Alerts & Waste
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/analytics/usage?days=14` | Public | Daily usage, weekly trends, 24h peak hours, cleaning frequency |
| `GET` | `/alerts?status=all` | Public | Filter maintenance alerts (`active`, `acknowledged`, `resolved`) |
| `PATCH` | `/alerts/{id}` | Admin | Acknowledge or resolve an alert |
| `GET` | `/alerts/waste/logs` | Public | Waste collection audit logs |
| `POST` | `/alerts/waste/collect` | Admin | Log dustbin collection & resolve `dustbin_full` alerts |

## Devices, Modes & AI
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/devices` | Public | List registered ESP32 devices |
| `GET` | `/devices/{id}` | Public | Device status + `AutomationConfig` |
| `POST` | `/devices/{id}/mode` | Admin | Switch between `simulation` and `hardware` |
| `POST` | `/devices/{id}/actuator` | Admin | Manual actuator toggle (enforces occupancy safety lock) |
| `POST` | `/devices/{id}/estop` | Admin | Engage Emergency Stop |
| `POST` | `/devices/{id}/estop/reset` | Admin | Reset Emergency Stop |
| `POST` | `/devices/{id}/simulate` | Admin | Inject synthetic test scenario (`odor_spike`, `low_water`, etc.) |
| `GET` | `/devices/{id}/commands` | Public | ESP32 HTTP command polling fallback |
| `PATCH` | `/devices/{id}/config` | Admin | Update thresholds & safety timeouts |
| `GET` | `/ai/insights` | Public | RandomForest forecast, IsolationForest anomalies, recommendations |

## WebSocket Protocol
- **URL**: `ws://localhost:8000/ws/live`
- **Server Broadcast**: `{"type": "telemetry", "data": <OverviewSnapshot>}` emitted every 2 seconds and immediately on control actions.

## MQTT Topics
- **ESP32 -> Backend**: `smart_toilet/{device_id}/telemetry` (QoS 1, JSON payload)
- **Backend -> ESP32**: `smart_toilet/{device_id}/commands` (QoS 1, `{"actuator": "exhaust_fan", "state": true}`)

