# System Architecture

## High-Level Architecture Diagram

```mermaid
flowchart LR
    subgraph Edge["ESP32 Edge Hardware Layer"]
        S["Sensors: PIR, Dual IR, MQ-135, 2x HC-SR04, Moisture, Leakage, YF-S201 Flow"]
        A["Actuators: Pump Relay, Fan Relay, Freshener Servo, Buzzer, 16x2 LCD"]
        MCU["ESP32 DevKit V1 + Local Safety Interlock"]
        S --> MCU
        MCU --> A
    end

    subgraph Transport["IoT Messaging"]
        MQTT["Mosquitto MQTT Broker\nsmart_toilet/{id}/telemetry & commands"]
        HTTP["HTTP REST Fallback\n/api/v1/sensors/telemetry"]
    end

    subgraph Backend["FastAPI Backend & AI Core"]
        HAL["Hardware Abstraction Layer\n(SimulationProvider | HardwareRelayProvider)"]
        AUTO["Automation & Safety Engine\n(Occupancy Guard, E-Stop, Dual Wash Verification)"]
        AI["AI Engine\n(RandomForestRegressor + IsolationForest)"]
        DB[("SQLAlchemy ORM\nSQLite / PostgreSQL")]
        WS["WebSocket Hub (/ws/live)"]
    end

    subgraph Frontend["React + Tailwind + Recharts Dashboard"]
        UI["7 Pages: Overview, Live Monitoring, Cleaning,\nAnalytics, Alerts, Devices, AI Insights"]
    end

    MCU -->|Primary| MQTT
    MCU -->|Fallback| HTTP
    MQTT --> HAL
    HTTP --> HAL
    HAL --> AUTO
    AUTO --> DB
    AUTO --> WS
    AI --> DB
    WS <--> UI
    UI <-->|JWT REST API| AUTO
```

## Architectural Separation of Concerns
1. **Hardware Abstraction (`backend/app/hardware/providers.py`)**: Isolates telemetry acquisition and actuator dispatch behind `HardwareInterface`, enabling seamless switching between `SimulationProvider` and `HardwareRelayProvider`.
2. **Automation & Safety Engine (`backend/app/automation/engine.py`)**: Enforces all deterministic safety rules (occupancy interlock, emergency stop, low-water lock, timeout cutoff, dual sensor cleaning verification).
3. **AI Predictive Layer (`backend/app/ai/predictor.py`)**: Computes 12-hour traffic forecasts (`RandomForestRegressor`), cleaning ETA predictions, and multivariate anomalies (`IsolationForest`).
4. **Presentation Layer (`frontend/`)**: Subscribes to `/ws/live` for 2-second streaming telemetry and invokes authenticated REST endpoints for operator actions.

