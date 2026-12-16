"""Initializes database tables and seeds realistic 14-day telemetry for immediate analytics & AI."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math
import random
from sqlalchemy.orm import Session

from app.auth import hash_password
from app.config import settings
from app.models import (
    Alert,
    AutomationConfig,
    CleaningCycle,
    Device,
    OccupancyEvent,
    SensorReading,
    User,
    WasteLog,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def seed_database(db: Session) -> None:
    # 1. Default admin user
    admin = db.query(User).filter(User.username == settings.DEFAULT_ADMIN_USERNAME).first()
    if not admin:
        admin = User(
            username=settings.DEFAULT_ADMIN_USERNAME,
            full_name="System Administrator",
            role="admin",
            hashed_password=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
            is_active=True,
        )
        db.add(admin)

    # 2. Default ESP32 Device & Automation Config
    device = db.query(Device).filter(Device.id == settings.DEFAULT_DEVICE_ID).first()
    if not device:
        device = Device(
            id=settings.DEFAULT_DEVICE_ID,
            name="Smart Restroom Unit #01",
            location="Central Metro Concourse - North Wing",
            firmware_version="v2.1.0-esp32",
            operation_mode=settings.INITIAL_MODE,
            is_online=True,
            emergency_stop=False,
            last_heartbeat=_utcnow(),
            users_since_last_clean=6,
            total_users_today=42,
            current_occupancy_count=0,
        )
        db.add(device)
        db.flush()

    config = db.query(AutomationConfig).filter(AutomationConfig.device_id == settings.DEFAULT_DEVICE_ID).first()
    if not config:
        config = AutomationConfig(device_id=settings.DEFAULT_DEVICE_ID)
        db.add(config)

    db.commit()

    # 3. Seed historical telemetry only if empty
    existing_readings = db.query(SensorReading).filter(SensorReading.device_id == settings.DEFAULT_DEVICE_ID).count()
    if existing_readings > 0:
        return

    rng = random.Random(42)
    now = _utcnow().replace(minute=0, second=0, microsecond=0)

    hourly_curve = {
        0: 1, 1: 0, 2: 0, 3: 0, 4: 1, 5: 2, 6: 4, 7: 8,
        8: 12, 9: 15, 10: 13, 11: 11, 12: 16, 13: 15, 14: 11, 15: 10,
        16: 11, 17: 14, 18: 16, 19: 12, 20: 9, 21: 6, 22: 4, 23: 2,
    }

    tank_pct = 92.0
    bin_pct = 12.0
    daily_counter = 0
    current_day = None
    users_since_clean = 0

    readings_batch: list[SensorReading] = []
    events_batch: list[OccupancyEvent] = []
    cleanings_batch: list[CleaningCycle] = []
    waste_batch: list[WasteLog] = []

    # 14 days * 24 hours = 336 hourly snapshots + realistic events
    for hours_ago in range(336, 0, -1):
        ts = now - timedelta(hours=hours_ago)
        if current_day != ts.date():
            current_day = ts.date()
            daily_counter = 0

        base_traffic = hourly_curve[ts.hour]
        if ts.weekday() >= 5:
            base_traffic = int(round(base_traffic * 1.18))
        entries = max(0, int(round(base_traffic + rng.uniform(-2, 3))))

        for i in range(entries):
            daily_counter += 1
            users_since_clean += 1
            ev_ts = ts + timedelta(minutes=rng.randint(0, 55))
            events_batch.append(
                OccupancyEvent(
                    device_id=settings.DEFAULT_DEVICE_ID,
                    timestamp=ev_ts,
                    event_type="entry",
                    people_inside=1,
                    daily_total=daily_counter,
                )
            )
            events_batch.append(
                OccupancyEvent(
                    device_id=settings.DEFAULT_DEVICE_ID,
                    timestamp=ev_ts + timedelta(minutes=2),
                    event_type="exit",
                    people_inside=0,
                    daily_total=daily_counter,
                )
            )

        # Odor correlates with recent usage
        gas_ppm = 105.0 + entries * 14.5 + rng.uniform(-12, 35)
        if gas_ppm > 350:
            aq_status = "Poor"
        elif gas_ppm > 220:
            aq_status = "Moderate"
        else:
            aq_status = "Good"

        bin_pct += entries * 0.48
        if bin_pct >= 88.0:
            waste_batch.append(
                WasteLog(
                    device_id=settings.DEFAULT_DEVICE_ID,
                    collected_at=ts + timedelta(minutes=30),
                    fill_level_before_pct=round(bin_pct, 1),
                    collected_by="Facility Crew A",
                    notes="Routine automated dispatch collection",
                )
            )
            bin_pct = 8.0

        # Auto cleaning trigger in historical seed
        flow_lpm = 0.0
        moisture = 14.0 + rng.uniform(0, 5)
        if users_since_clean >= 10:
            users_since_clean = 0
            tank_pct -= 3.8
            if tank_pct < 22.0:
                tank_pct = 95.0
            failed = rng.random() < 0.07
            cleanings_batch.append(
                CleaningCycle(
                    device_id=settings.DEFAULT_DEVICE_ID,
                    trigger_type="auto_usage",
                    status="Failed" if failed else "Completed",
                    started_at=ts + timedelta(minutes=45),
                    completed_at=ts + timedelta(minutes=45, seconds=18),
                    duration_seconds=18.0,
                    water_used_liters=0.0 if failed else round(rng.uniform(2.1, 2.8), 2),
                    pre_moisture_pct=round(moisture, 1),
                    peak_moisture_pct=round(moisture + (4.0 if failed else 48.0), 1),
                    post_moisture_pct=round(moisture + (1.0 if failed else 12.0), 1),
                    flow_verified=not failed,
                    moisture_verified=not failed,
                    verification_notes="Flow & floor moisture verified" if not failed else "Low flow detected on verification sensor",
                    failure_reason="Pump intake cavitation / zero flow" if failed else None,
                    initiated_by="automation",
                )
            )

        readings_batch.append(
            SensorReading(
                device_id=settings.DEFAULT_DEVICE_ID,
                timestamp=ts,
                occupied=False,
                occupancy_count_inside=0,
                entries_delta=entries,
                exits_delta=entries,
                gas_ppm=round(gas_ppm, 1),
                air_quality_status=aq_status,
                water_tank_pct=round(tank_pct, 1),
                water_tank_cm=round((100.0 - tank_pct) * 0.9 + 5.0, 1),
                dustbin_fill_pct=round(bin_pct, 1),
                dustbin_cm=round((100.0 - bin_pct) * 0.45 + 4.0, 1),
                floor_moisture_pct=round(moisture, 1),
                water_leakage=False,
                water_flow_lpm=flow_lpm,
                temperature_c=round(23.5 + 2.5 * math.sin(ts.hour / 24.0 * math.pi), 1),
                humidity_pct=round(48.0 + rng.uniform(-4, 8), 1),
                source="simulation",
            )
        )

    db.add_all(readings_batch)
    db.add_all(events_batch)
    db.add_all(cleanings_batch)
    db.add_all(waste_batch)

    # Seed sample historical alerts
    db.add_all(
        [
            Alert(
                device_id=settings.DEFAULT_DEVICE_ID,
                alert_type="high_gas",
                severity="warning",
                message="MQ-135 odor reading reached 388 ppm; exhaust fan & freshener activated.",
                status="resolved",
                created_at=now - timedelta(hours=18),
                resolved_at=now - timedelta(hours=17, minutes=45),
                resolved_by="automation",
            ),
            Alert(
                device_id=settings.DEFAULT_DEVICE_ID,
                alert_type="dustbin_full",
                severity="warning",
                message="Dustbin ultrasonic sensor reached 89% capacity. Waste collection completed.",
                status="resolved",
                created_at=now - timedelta(days=2, hours=5),
                resolved_at=now - timedelta(days=2, hours=4),
                resolved_by="Facility Crew A",
            ),
        ]
    )

    device.total_users_today = max(daily_counter, 24)
    device.users_since_last_clean = users_since_clean
    db.commit()

