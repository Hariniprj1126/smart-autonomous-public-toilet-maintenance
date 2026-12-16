"""FastAPI entrypoint with background simulation loop, MQTT listener, and WebSocket hub."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.automation.engine import automation_engine
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.hardware.providers import hardware_provider, simulation_provider
from app.models import Device
from app.mqtt.client import mqtt_manager
from app.realtime import ws_manager
from app.routers import ai, alerts, analytics, auth, cleaning, dashboard, devices, sensors
from app.routers.dashboard import build_live_snapshot
from app.seed import seed_database

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("smart_toilet")


def _handle_mqtt_telemetry(payload: dict) -> None:
    """Thread-safe callback invoked from Paho MQTT loop."""
    db = SessionLocal()
    try:
        hardware_provider.ingest_hardware_payload(payload)
        automation_engine.process_telemetry(db, payload)
    except Exception as exc:
        logger.error("MQTT telemetry ingestion error: %s", exc)
    finally:
        db.close()


async def _background_telemetry_loop() -> None:
    while True:
        try:
            db = SessionLocal()
            try:
                all_devices = db.query(Device).all()
                for dev in all_devices:
                    if dev.operation_mode == "simulation":
                        telemetry = simulation_provider.read_telemetry(dev.id)
                        automation_engine.process_telemetry(db, telemetry)
                automation_engine.check_device_heartbeats(db)
                snapshot = build_live_snapshot(db, settings.DEFAULT_DEVICE_ID)
            finally:
                db.close()

            if snapshot:
                await ws_manager.broadcast({"type": "telemetry", "data": snapshot})
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Background loop error: %s", exc)

        await asyncio.sleep(settings.SIMULATION_INTERVAL_SEC)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()

    mqtt_manager.start(_handle_mqtt_telemetry)
    bg_task = asyncio.create_task(_background_telemetry_loop())
    logger.info("Smart Toilet Backend started (mode=%s)", settings.INITIAL_MODE)
    try:
        yield
    finally:
        bg_task.cancel()
        try:
            await bg_task
        except asyncio.CancelledError:
            pass
        mqtt_manager.stop()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    auth.router,
    dashboard.router,
    sensors.router,
    cleaning.router,
    analytics.router,
    alerts.router,
    devices.router,
    ai.router,
):
    app.include_router(router, prefix=settings.API_PREFIX)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "mqtt_connected": mqtt_manager.connected,
    }


@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket):
    await ws_manager.connect(websocket)
    db = SessionLocal()
    try:
        snapshot = build_live_snapshot(db, settings.DEFAULT_DEVICE_ID)
    finally:
        db.close()
    if snapshot:
        await websocket.send_json({"type": "telemetry", "data": snapshot})

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception:
        await ws_manager.disconnect(websocket)

