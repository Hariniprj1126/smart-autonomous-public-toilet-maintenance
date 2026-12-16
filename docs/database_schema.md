# Database Schema (SQLite & PostgreSQL)

## Entity-Relationship Diagram

```mermaid
erDiagram
    USERS {
        int id PK
        string username UK
        string full_name
        string role
        string hashed_password
        bool is_active
        datetime created_at
    }
    DEVICES {
        string id PK
        string name
        string location
        string firmware_version
        string operation_mode
        bool is_online
        bool emergency_stop
        datetime last_heartbeat
        int users_since_last_clean
        int total_users_today
        int current_occupancy_count
        json sensor_health
        json actuator_state
    }
    AUTOMATION_CONFIGS {
        int id PK
        string device_id FK
        int usage_cleaning_threshold
        float gas_threshold_ppm
        float air_freshener_ppm
        float low_water_threshold_pct
        float dustbin_full_threshold_pct
        int cleaning_duration_sec
        int cleaning_timeout_sec
        bool auto_cleaning_enabled
    }
    SENSOR_READINGS {
        int id PK
        string device_id FK
        datetime timestamp
        bool occupied
        int occupancy_count_inside
        float gas_ppm
        string air_quality_status
        float water_tank_pct
        float dustbin_fill_pct
        float floor_moisture_pct
        bool water_leakage
        float water_flow_lpm
        string source
    }
    OCCUPANCY_EVENTS {
        int id PK
        string device_id FK
        datetime timestamp
        string event_type
        int people_inside
        int daily_total
    }
    CLEANING_CYCLES {
        int id PK
        string device_id FK
        string trigger_type
        string status
        datetime started_at
        datetime completed_at
        float duration_seconds
        float water_used_liters
        bool flow_verified
        bool moisture_verified
        text failure_reason
    }
    ALERTS {
        int id PK
        string device_id FK
        string alert_type
        string severity
        text message
        string status
        datetime created_at
        datetime resolved_at
    }
    WASTE_LOGS {
        int id PK
        string device_id FK
        datetime collected_at
        float fill_level_before_pct
        string collected_by
        text notes
    }

    DEVICES ||--|| AUTOMATION_CONFIGS : configures
    DEVICES ||--o{ SENSOR_READINGS : emits
    DEVICES ||--o{ OCCUPANCY_EVENTS : logs
    DEVICES ||--o{ CLEANING_CYCLES : executes
    DEVICES ||--o{ ALERTS : raises
    DEVICES ||--o{ WASTE_LOGS : tracks
```

## Migrating from SQLite to PostgreSQL
The SQLAlchemy engine in `backend/app/database.py` automatically detects the database dialect from `DATABASE_URL`:
1. Install driver: `pip install psycopg2-binary`
2. Set environment variable:
   ```bash
   export DATABASE_URL="postgresql+psycopg2://toilet_user:secret@localhost:5432/smart_toilet"
   ```
3. Start FastAPI (`uvicorn app.main:app`); all tables and initial seed records are created automatically.

