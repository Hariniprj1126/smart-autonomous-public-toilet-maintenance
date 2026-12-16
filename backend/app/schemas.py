"""Pydantic v2 schemas for API requests and responses."""
from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


# --- Auth ---
class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    full_name: str
    role: str


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


# --- Telemetry / Sensors ---
class SensorIngestPayload(BaseModel):
    device_id: str = "esp32-unit-01"
    occupied: bool = False
    occupancy_count_inside: int = Field(default=0, ge=0)
    entries_delta: int = Field(default=0, ge=0)
    exits_delta: int = Field(default=0, ge=0)
    gas_ppm: float = Field(default=120.0, ge=0)
    water_tank_pct: float = Field(default=85.0, ge=0, le=100)
    water_tank_cm: float = Field(default=18.0, ge=0)
    dustbin_fill_pct: float = Field(default=25.0, ge=0, le=100)
    dustbin_cm: float = Field(default=38.0, ge=0)
    floor_moisture_pct: float = Field(default=15.0, ge=0, le=100)
    water_leakage: bool = False
    water_flow_lpm: float = Field(default=0.0, ge=0)
    temperature_c: float = 24.5
    humidity_pct: float = Field(default=52.0, ge=0, le=100)
    sensor_health: Optional[dict[str, str]] = None
    actuator_state: Optional[dict[str, bool]] = None
    source: Literal["simulation", "mqtt", "http"] = "http"


class SensorReadingOut(BaseModel):
    id: int
    device_id: str
    timestamp: datetime
    occupied: bool
    occupancy_count_inside: int
    entries_delta: int
    exits_delta: int
    gas_ppm: float
    air_quality_status: str
    water_tank_pct: float
    water_tank_cm: float
    dustbin_fill_pct: float
    dustbin_cm: float
    floor_moisture_pct: float
    water_leakage: bool
    water_flow_lpm: float
    temperature_c: float
    humidity_pct: float
    source: str
    model_config = ConfigDict(from_attributes=True)


# --- Device & Config ---
class AutomationConfigOut(BaseModel):
    device_id: str
    usage_cleaning_threshold: int
    gas_threshold_ppm: float
    air_freshener_ppm: float
    low_water_threshold_pct: float
    dustbin_full_threshold_pct: float
    floor_wet_threshold_pct: float
    cleaning_duration_sec: int
    cleaning_timeout_sec: int
    sensor_heartbeat_timeout_sec: int
    auto_cleaning_enabled: bool
    auto_ventilation_enabled: bool
    auto_freshener_enabled: bool
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class AutomationConfigUpdate(BaseModel):
    usage_cleaning_threshold: Optional[int] = Field(default=None, ge=1, le=200)
    gas_threshold_ppm: Optional[float] = Field(default=None, ge=50, le=2000)
    air_freshener_ppm: Optional[float] = Field(default=None, ge=100, le=2000)
    low_water_threshold_pct: Optional[float] = Field(default=None, ge=5, le=80)
    dustbin_full_threshold_pct: Optional[float] = Field(default=None, ge=30, le=99)
    floor_wet_threshold_pct: Optional[float] = Field(default=None, ge=20, le=99)
    cleaning_duration_sec: Optional[int] = Field(default=None, ge=5, le=120)
    cleaning_timeout_sec: Optional[int] = Field(default=None, ge=10, le=300)
    sensor_heartbeat_timeout_sec: Optional[int] = Field(default=None, ge=5, le=300)
    auto_cleaning_enabled: Optional[bool] = None
    auto_ventilation_enabled: Optional[bool] = None
    auto_freshener_enabled: Optional[bool] = None


class DeviceOut(BaseModel):
    id: str
    name: str
    location: str
    firmware_version: str
    operation_mode: str
    is_online: bool
    emergency_stop: bool
    last_heartbeat: datetime
    users_since_last_clean: int
    total_users_today: int
    current_occupancy_count: int
    sensor_health: dict[str, Any]
    actuator_state: dict[str, Any]
    model_config = ConfigDict(from_attributes=True)


class ModeSwitchRequest(BaseModel):
    mode: Literal["simulation", "hardware"]


class ActuatorCommandRequest(BaseModel):
    actuator: Literal["water_pump", "exhaust_fan", "dispenser_servo", "buzzer"]
    state: bool


class SimulationScenarioRequest(BaseModel):
    scenario: Literal[
        "normal",
        "person_enter",
        "person_exit",
        "odor_spike",
        "low_water",
        "dustbin_full",
        "water_leak",
        "sensor_fault",
        "refill_water",
        "empty_dustbin",
    ]


# --- Cleaning ---
class CleaningTriggerRequest(BaseModel):
    device_id: str = "esp32-unit-01"
    force_verify_fail: bool = False


class CleaningCycleOut(BaseModel):
    id: int
    device_id: str
    trigger_type: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime]
    duration_seconds: float
    water_used_liters: float
    pre_moisture_pct: float
    peak_moisture_pct: float
    post_moisture_pct: float
    flow_verified: bool
    moisture_verified: bool
    verification_notes: Optional[str]
    failure_reason: Optional[str]
    initiated_by: str
    model_config = ConfigDict(from_attributes=True)


# --- Alerts & Waste ---
class AlertOut(BaseModel):
    id: int
    device_id: str
    alert_type: str
    severity: str
    message: str
    status: str
    created_at: datetime
    resolved_at: Optional[datetime]
    resolved_by: Optional[str]
    model_config = ConfigDict(from_attributes=True)


class AlertActionRequest(BaseModel):
    status: Literal["acknowledged", "resolved"]


class WasteCollectRequest(BaseModel):
    device_id: str = "esp32-unit-01"
    collected_by: str = "maintenance_staff"
    notes: Optional[str] = None


class WasteLogOut(BaseModel):
    id: int
    device_id: str
    collected_at: datetime
    fill_level_before_pct: float
    collected_by: str
    notes: Optional[str]
    model_config = ConfigDict(from_attributes=True)

