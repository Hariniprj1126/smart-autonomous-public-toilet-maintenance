"""Cleaning cycle management and verification logs router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.automation.engine import automation_engine
from app.config import settings
from app.database import get_db
from app.models import AutomationConfig, CleaningCycle, Device, User
from app.realtime import ws_manager
from app.routers.dashboard import build_live_snapshot
from app.schemas import CleaningCycleOut, CleaningTriggerRequest

router = APIRouter(prefix="/cleaning", tags=["Cleaning"])


@router.post("/trigger", response_model=CleaningCycleOut, status_code=201)
async def trigger_manual_cleaning(
    payload: CleaningTriggerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    device = db.query(Device).filter(Device.id == payload.device_id).first()
    config = db.query(AutomationConfig).filter(AutomationConfig.device_id == payload.device_id).first()
    if not device or not config:
        raise HTTPException(status_code=404, detail="Device not found")

    try:
        cycle = automation_engine.trigger_cleaning(
            db,
            device,
            config,
            trigger_type="manual",
            initiated_by=current_user.username,
            force_verify_fail=payload.force_verify_fail,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    snapshot = build_live_snapshot(db, device.id)
    if snapshot:
        await ws_manager.broadcast({"type": "telemetry", "data": snapshot})
    return cycle


@router.get("/history", response_model=list[CleaningCycleOut])
def get_cleaning_history(
    device_id: str = settings.DEFAULT_DEVICE_ID,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return (
        db.query(CleaningCycle)
        .filter(CleaningCycle.device_id == device_id)
        .order_by(CleaningCycle.started_at.desc())
        .limit(limit)
        .all()
    )

