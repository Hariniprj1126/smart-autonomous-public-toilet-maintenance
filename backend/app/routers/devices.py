"""Device management, mode switching, actuator control, E-Stop, and configuration router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.automation.engine import automation_engine
from app.database import get_db
from app.hardware.providers import hardware_provider, simulation_provider
from app.models import AutomationConfig, Device, User
from app.realtime import ws_manager
from app.routers.dashboard import build_live_snapshot
from app.schemas import (
    ActuatorCommandRequest,
    AutomationConfigOut,
    AutomationConfigUpdate,
    DeviceOut,
    ModeSwitchRequest,
    SimulationScenarioRequest,
)

router = APIRouter(prefix="/devices", tags=["Devices"])


@router.get("", response_model=list[DeviceOut])
def list_devices(db: Session = Depends(get_db)):
    return db.query(Device).all()


@router.get("/{device_id}")
def get_device_detail(device_id: str, db: Session = Depends(get_db)):
    device = db.query(Device).filter(Device.id == device_id).first()
    config = db.query(AutomationConfig).filter(AutomationConfig.device_id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return {
        "device": DeviceOut.model_validate(device),
        "config": AutomationConfigOut.model_validate(config) if config else None,
    }


@router.post("/{device_id}/mode", response_model=DeviceOut)
async def switch_operation_mode(
    device_id: str,
    payload: ModeSwitchRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    device.operation_mode = payload.mode
    if payload.mode == "simulation":
        device.is_online = True
    db.commit()
    db.refresh(device)

    snapshot = build_live_snapshot(db, device_id)
    if snapshot:
        await ws_manager.broadcast({"type": "telemetry", "data": snapshot})
    return device


@router.post("/{device_id}/actuator")
async def control_actuator(
    device_id: str,
    payload: ActuatorCommandRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    try:
        state = automation_engine.set_actuator(db, device, payload.actuator, payload.state)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    snapshot = build_live_snapshot(db, device_id)
    if snapshot:
        await ws_manager.broadcast({"type": "telemetry", "data": snapshot})
    return {"device_id": device_id, "actuator_state": state}


@router.post("/{device_id}/estop", response_model=DeviceOut)
async def engage_estop(
    device_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    device = automation_engine.engage_emergency_stop(db, device, actor=current_user.username)
    snapshot = build_live_snapshot(db, device_id)
    if snapshot:
        await ws_manager.broadcast({"type": "telemetry", "data": snapshot})
    return device


@router.post("/{device_id}/estop/reset", response_model=DeviceOut)
async def reset_estop(
    device_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    device = automation_engine.reset_emergency_stop(db, device, actor=current_user.username)
    snapshot = build_live_snapshot(db, device_id)
    if snapshot:
        await ws_manager.broadcast({"type": "telemetry", "data": snapshot})
    return device


@router.post("/{device_id}/simulate")
async def inject_simulation_scenario(
    device_id: str,
    payload: SimulationScenarioRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    if device.operation_mode != "simulation":
        raise HTTPException(status_code=400, detail="Scenarios can only be injected in simulation mode.")

    res = simulation_provider.apply_scenario(device_id, payload.scenario)
    # Immediately sample and process one tick so UI reacts instantaneously
    telemetry = simulation_provider.read_telemetry(device_id)
    automation_engine.process_telemetry(db, telemetry)
    snapshot = build_live_snapshot(db, device_id)
    if snapshot:
        await ws_manager.broadcast({"type": "telemetry", "data": snapshot})
    return res


@router.get("/{device_id}/commands")
def poll_hardware_commands(device_id: str, db: Session = Depends(get_db)):
    """HTTP polling endpoint for ESP32 hardware when MQTT broker is not used."""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return {
        "device_id": device_id,
        "emergency_stop": device.emergency_stop,
        "desired_actuators": hardware_provider.get_actuators(device_id),
        "queued_commands": hardware_provider.pop_pending_commands(device_id),
    }


@router.patch("/{device_id}/config", response_model=AutomationConfigOut)
def update_device_config(
    device_id: str,
    payload: AutomationConfigUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    config = db.query(AutomationConfig).filter(AutomationConfig.device_id == device_id).first()
    if not config:
        raise HTTPException(status_code=404, detail="Device configuration not found")

    updates = payload.model_dump(exclude_unset=True)
    for key, val in updates.items():
        setattr(config, key, val)
    db.commit()
    db.refresh(config)
    return config

