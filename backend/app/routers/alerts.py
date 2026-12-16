"""Maintenance alerts and waste collection tracking router."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.config import settings
from app.database import get_db
from app.hardware.providers import simulation_provider
from app.models import Alert, Device, SensorReading, User, WasteLog
from app.schemas import AlertActionRequest, AlertOut, WasteCollectRequest, WasteLogOut

router = APIRouter(prefix="/alerts", tags=["Alerts & Waste"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@router.get("", response_model=list[AlertOut])
def list_alerts(
    device_id: str = settings.DEFAULT_DEVICE_ID,
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
):
    q = db.query(Alert).filter(Alert.device_id == device_id)
    if status and status != "all":
        q = q.filter(Alert.status == status)
    return q.order_by(Alert.created_at.desc()).limit(limit).all()


@router.patch("/{alert_id}", response_model=AlertOut)
def update_alert(
    alert_id: int,
    payload: AlertActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.status = payload.status
    if payload.status == "resolved":
        alert.resolved_at = _utcnow()
        alert.resolved_by = current_user.username
    db.commit()
    db.refresh(alert)
    return alert


@router.get("/waste/logs", response_model=list[WasteLogOut])
def list_waste_logs(
    device_id: str = settings.DEFAULT_DEVICE_ID,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return (
        db.query(WasteLog)
        .filter(WasteLog.device_id == device_id)
        .order_by(WasteLog.collected_at.desc())
        .limit(limit)
        .all()
    )


@router.post("/waste/collect", response_model=WasteLogOut, status_code=201)
def record_waste_collection(
    payload: WasteCollectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    device = db.query(Device).filter(Device.id == payload.device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    latest = (
        db.query(SensorReading)
        .filter(SensorReading.device_id == payload.device_id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    fill_before = latest.dustbin_fill_pct if latest else 0.0

    log = WasteLog(
        device_id=payload.device_id,
        collected_at=_utcnow(),
        fill_level_before_pct=fill_before,
        collected_by=payload.collected_by or current_user.username,
        notes=payload.notes or "Waste bin emptied and sanitized",
    )
    db.add(log)

    if device.operation_mode == "simulation":
        simulation_provider.apply_scenario(device.id, "empty_dustbin")

    active_bin_alerts = (
        db.query(Alert)
        .filter(
            Alert.device_id == payload.device_id,
            Alert.alert_type == "dustbin_full",
            Alert.status != "resolved",
        )
        .all()
    )
    for al in active_bin_alerts:
        al.status = "resolved"
        al.resolved_at = _utcnow()
        al.resolved_by = current_user.username

    db.commit()
    db.refresh(log)
    return log

