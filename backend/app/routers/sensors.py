"""Sensor telemetry ingestion and historical stream router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.automation.engine import automation_engine
from app.config import settings
from app.database import get_db
from app.hardware.providers import hardware_provider
from app.models import SensorReading
from app.realtime import ws_manager
from app.routers.dashboard import build_live_snapshot
from app.schemas import SensorIngestPayload, SensorReadingOut

router = APIRouter(prefix="/sensors", tags=["Sensors"])


@router.post("/telemetry", response_model=SensorReadingOut, status_code=201)
async def ingest_telemetry(
    payload: SensorIngestPayload,
    db: Session = Depends(get_db),
):
    data = payload.model_dump()
    hardware_provider.ingest_hardware_payload(data)
    reading = automation_engine.process_telemetry(db, data)
    snapshot = build_live_snapshot(db, payload.device_id)
    if snapshot:
        await ws_manager.broadcast({"type": "telemetry", "data": snapshot})
    return reading


@router.get("/latest", response_model=SensorReadingOut)
def get_latest_reading(
    device_id: str = settings.DEFAULT_DEVICE_ID,
    db: Session = Depends(get_db),
):
    reading = (
        db.query(SensorReading)
        .filter(SensorReading.device_id == device_id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    if not reading:
        raise HTTPException(status_code=404, detail="No sensor readings available")
    return reading


@router.get("/history", response_model=list[SensorReadingOut])
def get_sensor_history(
    device_id: str = settings.DEFAULT_DEVICE_ID,
    limit: int = Query(default=60, ge=1, le=500),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(SensorReading)
        .filter(SensorReading.device_id == device_id)
        .order_by(SensorReading.timestamp.desc())
        .limit(limit)
        .all()
    )
    return list(reversed(rows))

