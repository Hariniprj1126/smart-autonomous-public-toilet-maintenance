"""Overview Dashboard aggregation router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Alert, AutomationConfig, CleaningCycle, Device, SensorReading
from app.mqtt.client import mqtt_manager

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def build_live_snapshot(db: Session, device_id: str) -> dict | None:
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        return None
    config = db.query(AutomationConfig).filter(AutomationConfig.device_id == device_id).first()
    latest = (
        db.query(SensorReading)
        .filter(SensorReading.device_id == device_id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    latest_cleaning = (
        db.query(CleaningCycle)
        .filter(CleaningCycle.device_id == device_id)
        .order_by(CleaningCycle.started_at.desc())
        .first()
    )
    active_alerts = (
        db.query(Alert)
        .filter(Alert.device_id == device_id, Alert.status != "resolved")
        .order_by(Alert.created_at.desc())
        .all()
    )

    return {
        "device": {
            "id": device.id,
            "name": device.name,
            "location": device.location,
            "firmware_version": device.firmware_version,
            "operation_mode": device.operation_mode,
            "is_online": device.is_online,
            "emergency_stop": device.emergency_stop,
            "last_heartbeat": device.last_heartbeat.isoformat(),
            "users_since_last_clean": device.users_since_last_clean,
            "total_users_today": device.total_users_today,
            "current_occupancy_count": device.current_occupancy_count,
            "sensor_health": device.sensor_health,
            "actuator_state": device.actuator_state,
            "mqtt_connected": mqtt_manager.connected,
        },
        "config": {
            "usage_cleaning_threshold": config.usage_cleaning_threshold if config else 10,
            "gas_threshold_ppm": config.gas_threshold_ppm if config else 350.0,
            "air_freshener_ppm": config.air_freshener_ppm if config else 450.0,
            "low_water_threshold_pct": config.low_water_threshold_pct if config else 20.0,
            "dustbin_full_threshold_pct": config.dustbin_full_threshold_pct if config else 85.0,
            "auto_cleaning_enabled": config.auto_cleaning_enabled if config else True,
            "auto_ventilation_enabled": config.auto_ventilation_enabled if config else True,
            "auto_freshener_enabled": config.auto_freshener_enabled if config else True,
        },
        "latest_reading": {
            "id": latest.id,
            "timestamp": latest.timestamp.isoformat(),
            "occupied": latest.occupied,
            "occupancy_count_inside": latest.occupancy_count_inside,
            "gas_ppm": latest.gas_ppm,
            "air_quality_status": latest.air_quality_status,
            "water_tank_pct": latest.water_tank_pct,
            "water_tank_cm": latest.water_tank_cm,
            "dustbin_fill_pct": latest.dustbin_fill_pct,
            "dustbin_cm": latest.dustbin_cm,
            "floor_moisture_pct": latest.floor_moisture_pct,
            "water_leakage": latest.water_leakage,
            "water_flow_lpm": latest.water_flow_lpm,
            "temperature_c": latest.temperature_c,
            "humidity_pct": latest.humidity_pct,
            "source": latest.source,
        }
        if latest
        else None,
        "cleaning_status": {
            "id": latest_cleaning.id,
            "status": latest_cleaning.status,
            "trigger_type": latest_cleaning.trigger_type,
            "started_at": latest_cleaning.started_at.isoformat(),
            "completed_at": latest_cleaning.completed_at.isoformat() if latest_cleaning.completed_at else None,
            "flow_verified": latest_cleaning.flow_verified,
            "moisture_verified": latest_cleaning.moisture_verified,
            "verification_notes": latest_cleaning.verification_notes,
            "failure_reason": latest_cleaning.failure_reason,
        }
        if latest_cleaning
        else {"status": "Idle"},
        "active_alerts_count": len(active_alerts),
        "active_alerts": [
            {
                "id": a.id,
                "alert_type": a.alert_type,
                "severity": a.severity,
                "message": a.message,
                "status": a.status,
                "created_at": a.created_at.isoformat(),
            }
            for a in active_alerts[:10]
        ],
    }


@router.get("/overview")
def get_overview(
    device_id: str = settings.DEFAULT_DEVICE_ID,
    db: Session = Depends(get_db),
):
    snapshot = build_live_snapshot(db, device_id)
    if not snapshot:
        raise HTTPException(status_code=404, detail="Device not found")
    return snapshot

