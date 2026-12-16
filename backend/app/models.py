"""SQLAlchemy ORM models for the Smart Autonomous Public Toilet Maintenance System."""
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False, default="Facility Admin")
    role = Column(String(32), nullable=False, default="admin")
    hashed_password = Column(String(256), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class Device(Base):
    __tablename__ = "devices"

    id = Column(String(64), primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    location = Column(String(160), nullable=False, default="Public Plaza Restroom - Bay 1")
    firmware_version = Column(String(32), nullable=False, default="v2.1.0")
    operation_mode = Column(String(24), nullable=False, default="simulation")
    is_online = Column(Boolean, nullable=False, default=True)
    emergency_stop = Column(Boolean, nullable=False, default=False)
    last_heartbeat = Column(DateTime, nullable=False, default=utcnow)
    users_since_last_clean = Column(Integer, nullable=False, default=0)
    total_users_today = Column(Integer, nullable=False, default=0)
    current_occupancy_count = Column(Integer, nullable=False, default=0)
    sensor_health = Column(
        JSON,
        nullable=False,
        default=lambda: {
            "pir": "ok",
            "ir_entry": "ok",
            "ir_exit": "ok",
            "mq135": "ok",
            "ultrasonic_tank": "ok",
            "ultrasonic_bin": "ok",
            "moisture": "ok",
            "leakage": "ok",
            "flow_sensor": "ok",
        },
    )
    actuator_state = Column(
        JSON,
        nullable=False,
        default=lambda: {
            "water_pump": False,
            "exhaust_fan": False,
            "dispenser_servo": False,
            "buzzer": False,
        },
    )
    created_at = Column(DateTime, nullable=False, default=utcnow)

    readings = relationship("SensorReading", back_populates="device", cascade="all, delete-orphan")
    cleaning_cycles = relationship("CleaningCycle", back_populates="device", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="device", cascade="all, delete-orphan")
    config = relationship("AutomationConfig", back_populates="device", uselist=False, cascade="all, delete-orphan")


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, default=utcnow, index=True)
    occupied = Column(Boolean, nullable=False, default=False)
    occupancy_count_inside = Column(Integer, nullable=False, default=0)
    entries_delta = Column(Integer, nullable=False, default=0)
    exits_delta = Column(Integer, nullable=False, default=0)
    gas_ppm = Column(Float, nullable=False, default=120.0)
    air_quality_status = Column(String(24), nullable=False, default="Good")
    water_tank_pct = Column(Float, nullable=False, default=85.0)
    water_tank_cm = Column(Float, nullable=False, default=18.0)
    dustbin_fill_pct = Column(Float, nullable=False, default=25.0)
    dustbin_cm = Column(Float, nullable=False, default=38.0)
    floor_moisture_pct = Column(Float, nullable=False, default=15.0)
    water_leakage = Column(Boolean, nullable=False, default=False)
    water_flow_lpm = Column(Float, nullable=False, default=0.0)
    temperature_c = Column(Float, nullable=False, default=24.5)
    humidity_pct = Column(Float, nullable=False, default=52.0)
    source = Column(String(24), nullable=False, default="simulation")

    device = relationship("Device", back_populates="readings")


class OccupancyEvent(Base):
    __tablename__ = "occupancy_events"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, default=utcnow, index=True)
    event_type = Column(String(24), nullable=False)  # entry | exit
    people_inside = Column(Integer, nullable=False, default=0)
    daily_total = Column(Integer, nullable=False, default=0)


class CleaningCycle(Base):
    __tablename__ = "cleaning_cycles"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    trigger_type = Column(String(32), nullable=False)  # auto_usage | auto_odor | manual | ai_predicted
    status = Column(String(24), nullable=False, default="Pending", index=True)  # Pending | In Progress | Completed | Failed
    started_at = Column(DateTime, nullable=False, default=utcnow, index=True)
    completed_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Float, nullable=False, default=0.0)
    water_used_liters = Column(Float, nullable=False, default=0.0)
    pre_moisture_pct = Column(Float, nullable=False, default=0.0)
    peak_moisture_pct = Column(Float, nullable=False, default=0.0)
    post_moisture_pct = Column(Float, nullable=False, default=0.0)
    flow_verified = Column(Boolean, nullable=False, default=False)
    moisture_verified = Column(Boolean, nullable=False, default=False)
    verification_notes = Column(Text, nullable=True)
    failure_reason = Column(Text, nullable=True)
    initiated_by = Column(String(64), nullable=False, default="automation")

    device = relationship("Device", back_populates="cleaning_cycles")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_type = Column(String(32), nullable=False, index=True)
    severity = Column(String(16), nullable=False, default="warning")  # info | warning | critical
    message = Column(Text, nullable=False)
    status = Column(String(24), nullable=False, default="active", index=True)  # active | acknowledged | resolved
    created_at = Column(DateTime, nullable=False, default=utcnow, index=True)
    resolved_at = Column(DateTime, nullable=True)
    resolved_by = Column(String(64), nullable=True)

    device = relationship("Device", back_populates="alerts")


class WasteLog(Base):
    __tablename__ = "waste_logs"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    collected_at = Column(DateTime, nullable=False, default=utcnow, index=True)
    fill_level_before_pct = Column(Float, nullable=False)
    collected_by = Column(String(64), nullable=False, default="maintenance_staff")
    notes = Column(Text, nullable=True)


class AutomationConfig(Base):
    __tablename__ = "automation_configs"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), ForeignKey("devices.id", ondelete="CASCADE"), unique=True, nullable=False)
    usage_cleaning_threshold = Column(Integer, nullable=False, default=10)
    gas_threshold_ppm = Column(Float, nullable=False, default=350.0)
    air_freshener_ppm = Column(Float, nullable=False, default=450.0)
    low_water_threshold_pct = Column(Float, nullable=False, default=20.0)
    dustbin_full_threshold_pct = Column(Float, nullable=False, default=85.0)
    floor_wet_threshold_pct = Column(Float, nullable=False, default=65.0)
    cleaning_duration_sec = Column(Integer, nullable=False, default=16)
    cleaning_timeout_sec = Column(Integer, nullable=False, default=45)
    sensor_heartbeat_timeout_sec = Column(Integer, nullable=False, default=30)
    auto_cleaning_enabled = Column(Boolean, nullable=False, default=True)
    auto_ventilation_enabled = Column(Boolean, nullable=False, default=True)
    auto_freshener_enabled = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    device = relationship("Device", back_populates="config")

