"""Automation Engine with safety interlocks, verified cleaning state machine, and fault detection."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.hardware.providers import (
    HardwareInterface,
    hardware_provider,
    simulation_provider,
)
from app.models import (
    Alert,
    AutomationConfig,
    CleaningCycle,
    Device,
    OccupancyEvent,
    SensorReading,
)
from app.mqtt.client import mqtt_manager


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def classify_air_quality(gas_ppm: float) -> str:
    if gas_ppm < 200:
        return "Good"
    if gas_ppm < 350:
        return "Moderate"
    if gas_ppm < 500:
        return "Poor"
    return "Hazardous"


@dataclass
class ActiveCleaningTracker:
    cycle_id: int
    started_at: datetime
    pre_moisture_pct: float
    peak_moisture_pct: float
    flow_samples: list[float]
    target_duration_sec: int
    timeout_sec: int


class AutomationEngine:
    """Evaluates telemetry against safety rules and drives cleaning/ventilation/alerting."""

    def __init__(self) -> None:
        self._active_cleanings: dict[str, ActiveCleaningTracker] = {}

    def get_provider(self, device: Device) -> HardwareInterface:
        return simulation_provider if device.operation_mode == "simulation" else hardware_provider

    def set_actuator(self, db: Session, device: Device, actuator: str, state: bool) -> dict[str, bool]:
        # Hard safety lock: never activate water pump while person is detected or during emergency stop
        if actuator == "water_pump" and state:
            if device.emergency_stop:
                raise ValueError("Cannot activate water pump while Emergency Stop is engaged.")
            if device.current_occupancy_count > 0:
                raise ValueError("SAFETY LOCK: Cannot activate water pump while a person is inside.")
        if device.emergency_stop and state and actuator in ("water_pump", "exhaust_fan", "dispenser_servo"):
            raise ValueError("Cannot activate actuators while Emergency Stop is engaged.")

        provider = self.get_provider(device)
        provider.set_actuator(device.id, actuator, state)
        if device.operation_mode == "hardware":
            mqtt_manager.publish_command(device.id, {"actuator": actuator, "state": state})

        act_state = dict(device.actuator_state or {})
        act_state[actuator] = bool(state)
        device.actuator_state = act_state
        db.commit()
        return act_state

    def engage_emergency_stop(self, db: Session, device: Device, actor: str = "admin") -> Device:
        device.emergency_stop = True
        provider = self.get_provider(device)
        for act in ("water_pump", "exhaust_fan", "dispenser_servo"):
            provider.set_actuator(device.id, act, False)
            if device.operation_mode == "hardware":
                mqtt_manager.publish_command(device.id, {"actuator": act, "state": False})

        device.actuator_state = {
            "water_pump": False,
            "exhaust_fan": False,
            "dispenser_servo": False,
            "buzzer": True,
        }
        provider.set_actuator(device.id, "buzzer", True)

        # Abort any in-progress cleaning cycle immediately
        tracker = self._active_cleanings.pop(device.id, None)
        if tracker:
            cycle = db.query(CleaningCycle).filter(CleaningCycle.id == tracker.cycle_id).first()
            if cycle and cycle.status == "In Progress":
                cycle.status = "Failed"
                cycle.completed_at = _utcnow()
                cycle.duration_seconds = round((cycle.completed_at - tracker.started_at).total_seconds(), 1)
                cycle.failure_reason = f"Emergency Stop engaged by {actor}"
                cycle.verification_notes = "Cycle aborted before verification."

        self._ensure_active_alert(
            db,
            device.id,
            alert_type="emergency_stop",
            severity="critical",
            message=f"EMERGENCY STOP engaged by {actor}. All cleaning pumps and motors halted.",
        )
        db.commit()
        db.refresh(device)
        return device

    def reset_emergency_stop(self, db: Session, device: Device, actor: str = "admin") -> Device:
        device.emergency_stop = False
        provider = self.get_provider(device)
        provider.set_actuator(device.id, "buzzer", False)
        act = dict(device.actuator_state or {})
        act["buzzer"] = False
        device.actuator_state = act

        active_estop = (
            db.query(Alert)
            .filter(
                Alert.device_id == device.id,
                Alert.alert_type == "emergency_stop",
                Alert.status != "resolved",
            )
            .all()
        )
        for al in active_estop:
            al.status = "resolved"
            al.resolved_at = _utcnow()
            al.resolved_by = actor
        db.commit()
        db.refresh(device)
        return device

    def trigger_cleaning(
        self,
        db: Session,
        device: Device,
        config: AutomationConfig,
        trigger_type: str = "manual",
        initiated_by: str = "admin",
        force_verify_fail: bool = False,
    ) -> CleaningCycle:
        if device.emergency_stop:
            raise ValueError("Emergency Stop is active. Reset E-Stop before starting cleaning.")
        if device.current_occupancy_count > 0:
            raise ValueError("SAFETY INTERLOCK: Person detected inside restroom. Cleaning blocked.")
        if device.id in self._active_cleanings:
            raise ValueError("A cleaning cycle is already in progress.")

        latest = (
            db.query(SensorReading)
            .filter(SensorReading.device_id == device.id)
            .order_by(SensorReading.timestamp.desc())
            .first()
        )
        water_pct = latest.water_tank_pct if latest else 80.0
        leakage = latest.water_leakage if latest else False
        pre_moisture = latest.floor_moisture_pct if latest else 15.0

        if water_pct <= config.low_water_threshold_pct:
            raise ValueError(
                f"Low water tank level ({water_pct:.1f}% <= {config.low_water_threshold_pct:.0f}%). Water-dependent cleaning disabled."
            )
        if leakage:
            raise ValueError("Water leakage detected on floor sensor. Pump locked until resolved.")

        if device.operation_mode == "simulation" and force_verify_fail:
            simulation_provider.set_force_flow_fault(device.id, True)

        now = _utcnow()
        cycle = CleaningCycle(
            device_id=device.id,
            trigger_type=trigger_type,
            status="Pending",
            started_at=now,
            pre_moisture_pct=pre_moisture,
            peak_moisture_pct=pre_moisture,
            post_moisture_pct=pre_moisture,
            initiated_by=initiated_by,
        )
        db.add(cycle)
        db.flush()

        # Transition immediately from Pending -> In Progress and activate pump
        cycle.status = "In Progress"
        self.set_actuator(db, device, "water_pump", True)

        self._active_cleanings[device.id] = ActiveCleaningTracker(
            cycle_id=cycle.id,
            started_at=now,
            pre_moisture_pct=pre_moisture,
            peak_moisture_pct=pre_moisture,
            flow_samples=[],
            target_duration_sec=config.cleaning_duration_sec,
            timeout_sec=config.cleaning_timeout_sec,
        )
        db.commit()
        db.refresh(cycle)
        return cycle

    def process_telemetry(self, db: Session, payload: dict[str, Any]) -> SensorReading:
        device_id = payload["device_id"]
        device = db.query(Device).filter(Device.id == device_id).first()
        if not device:
            device = Device(id=device_id, name=f"Unit {device_id}", operation_mode="hardware")
            db.add(device)
            db.flush()
            db.add(AutomationConfig(device_id=device_id))
            db.flush()

        config = db.query(AutomationConfig).filter(AutomationConfig.device_id == device_id).first()
        now = _utcnow()

        # Update device connectivity & counts
        device.is_online = True
        device.last_heartbeat = now
        entries_delta = int(payload.get("entries_delta", 0))
        exits_delta = int(payload.get("exits_delta", 0))
        occ_count = int(payload.get("occupancy_count_inside", 1 if payload.get("occupied") else 0))
        occupied = bool(payload.get("occupied", occ_count > 0)) or occ_count > 0

        device.current_occupancy_count = occ_count
        if entries_delta > 0:
            device.total_users_today += entries_delta
            device.users_since_last_clean += entries_delta
            for _ in range(entries_delta):
                db.add(
                    OccupancyEvent(
                        device_id=device_id,
                        timestamp=now,
                        event_type="entry",
                        people_inside=occ_count,
                        daily_total=device.total_users_today,
                    )
                )
        if exits_delta > 0:
            for _ in range(exits_delta):
                db.add(
                    OccupancyEvent(
                        device_id=device_id,
                        timestamp=now,
                        event_type="exit",
                        people_inside=occ_count,
                        daily_total=device.total_users_today,
                    )
                )

        if payload.get("sensor_health"):
            device.sensor_health = payload["sensor_health"]

        gas_ppm = float(payload.get("gas_ppm", 120.0))
        aq_status = classify_air_quality(gas_ppm)
        water_pct = float(payload.get("water_tank_pct", 85.0))
        dustbin_pct = float(payload.get("dustbin_fill_pct", 25.0))
        floor_moisture = float(payload.get("floor_moisture_pct", 15.0))
        leakage = bool(payload.get("water_leakage", False))
        flow_lpm = float(payload.get("water_flow_lpm", 0.0))

        reading = SensorReading(
            device_id=device_id,
            timestamp=now,
            occupied=occupied,
            occupancy_count_inside=occ_count,
            entries_delta=entries_delta,
            exits_delta=exits_delta,
            gas_ppm=gas_ppm,
            air_quality_status=aq_status,
            water_tank_pct=water_pct,
            water_tank_cm=float(payload.get("water_tank_cm", 18.0)),
            dustbin_fill_pct=dustbin_pct,
            dustbin_cm=float(payload.get("dustbin_cm", 38.0)),
            floor_moisture_pct=floor_moisture,
            water_leakage=leakage,
            water_flow_lpm=flow_lpm,
            temperature_c=float(payload.get("temperature_c", 24.5)),
            humidity_pct=float(payload.get("humidity_pct", 52.0)),
            source=payload.get("source", device.operation_mode),
        )
        db.add(reading)

        # Evaluate cleaning cycle in progress (including safety abort & verification)
        self._evaluate_active_cleaning(db, device, config, reading)

        # Evaluate sensor faults
        self._evaluate_sensor_health(db, device)

        # Evaluate water level & leakage alerts
        if water_pct <= config.low_water_threshold_pct:
            self._ensure_active_alert(
                db,
                device_id,
                "low_water",
                "critical",
                f"Water tank level critically low ({water_pct:.1f}%). Cleaning pump disabled.",
            )
            if (device.actuator_state or {}).get("water_pump"):
                self._force_pump_off(device)
        else:
            self._auto_resolve_alert(db, device_id, "low_water")

        if leakage:
            self._ensure_active_alert(
                db,
                device_id,
                "water_leakage",
                "critical",
                "Water leakage detected by floor leakage sensor! Valve/pump locked.",
            )
            if (device.actuator_state or {}).get("water_pump"):
                self._force_pump_off(device)
        else:
            self._auto_resolve_alert(db, device_id, "water_leakage")

        # Evaluate dustbin capacity
        if dustbin_pct >= config.dustbin_full_threshold_pct:
            self._ensure_active_alert(
                db,
                device_id,
                "dustbin_full",
                "warning",
                f"Dustbin capacity reached {dustbin_pct:.1f}% (threshold {config.dustbin_full_threshold_pct:.0f}%). Dispatch waste collection.",
            )
        else:
            self._auto_resolve_alert(db, device_id, "dustbin_full")

        # Evaluate odor control & exhaust fan / air freshener
        self._evaluate_odor_control(db, device, config, gas_ppm)

        # Evaluate automatic cleaning trigger when unoccupied
        if (
            not device.emergency_stop
            and not occupied
            and occ_count == 0
            and device.id not in self._active_cleanings
            and config.auto_cleaning_enabled
            and device.users_since_last_clean >= config.usage_cleaning_threshold
            and water_pct > config.low_water_threshold_pct
            and not leakage
        ):
            try:
                self.trigger_cleaning(
                    db,
                    device,
                    config,
                    trigger_type="auto_usage",
                    initiated_by="automation",
                )
            except ValueError:
                pass

        # Sync actuator state snapshot
        device.actuator_state = self.get_provider(device).get_actuators(device_id)
        db.commit()
        db.refresh(reading)
        return reading

    def _force_pump_off(self, device: Device) -> None:
        provider = self.get_provider(device)
        provider.set_actuator(device.id, "water_pump", False)
        if device.operation_mode == "hardware":
            mqtt_manager.publish_command(device.id, {"actuator": "water_pump", "state": False})

    def _evaluate_active_cleaning(
        self,
        db: Session,
        device: Device,
        config: AutomationConfig,
        reading: SensorReading,
    ) -> None:
        tracker = self._active_cleanings.get(device.id)
        if not tracker:
            return

        cycle = db.query(CleaningCycle).filter(CleaningCycle.id == tracker.cycle_id).first()
        if not cycle:
            self._active_cleanings.pop(device.id, None)
            return

        elapsed = (_utcnow() - tracker.started_at).total_seconds()
        tracker.peak_moisture_pct = max(tracker.peak_moisture_pct, reading.floor_moisture_pct)
        tracker.flow_samples.append(reading.water_flow_lpm)

        # 1. Occupancy safety abort
        if reading.occupied or reading.occupancy_count_inside > 0:
            self._force_pump_off(device)
            cycle.status = "Failed"
            cycle.completed_at = _utcnow()
            cycle.duration_seconds = round(elapsed, 1)
            cycle.peak_moisture_pct = tracker.peak_moisture_pct
            cycle.post_moisture_pct = reading.floor_moisture_pct
            cycle.failure_reason = "Safety abort: Human occupancy detected during cleaning."
            cycle.verification_notes = "Pump halted immediately by occupancy interlock."
            self._active_cleanings.pop(device.id, None)
            self._ensure_active_alert(
                db,
                device.id,
                "cleaning_failure",
                "warning",
                cycle.failure_reason,
            )
            return

        # 2. Low-water abort mid-cycle
        if reading.water_tank_pct <= config.low_water_threshold_pct:
            self._force_pump_off(device)
            cycle.status = "Failed"
            cycle.completed_at = _utcnow()
            cycle.duration_seconds = round(elapsed, 1)
            cycle.failure_reason = "Low water tank threshold reached during cleaning cycle."
            self._active_cleanings.pop(device.id, None)
            self._ensure_active_alert(db, device.id, "cleaning_failure", "critical", cycle.failure_reason)
            return

        # 3. Safety timeout check
        if elapsed >= tracker.timeout_sec:
            self._force_pump_off(device)
            cycle.status = "Failed"
            cycle.completed_at = _utcnow()
            cycle.duration_seconds = round(elapsed, 1)
            cycle.failure_reason = f"Safety timeout exceeded ({tracker.timeout_sec}s)."
            self._active_cleanings.pop(device.id, None)
            self._ensure_active_alert(db, device.id, "cleaning_failure", "critical", cycle.failure_reason)
            return

        # 4. Target duration reached -> turn off pump and run sensor verification!
        if elapsed >= tracker.target_duration_sec:
            self._force_pump_off(device)
            avg_flow = sum(tracker.flow_samples) / max(1, len(tracker.flow_samples))
            flow_verified = avg_flow >= 0.5
            moisture_delta = tracker.peak_moisture_pct - tracker.pre_moisture_pct
            moisture_verified = moisture_delta >= 12.0 or tracker.peak_moisture_pct >= 35.0

            cycle.completed_at = _utcnow()
            cycle.duration_seconds = round(elapsed, 1)
            cycle.peak_moisture_pct = round(tracker.peak_moisture_pct, 1)
            cycle.post_moisture_pct = round(reading.floor_moisture_pct, 1)
            cycle.flow_verified = flow_verified
            cycle.moisture_verified = moisture_verified
            cycle.water_used_liters = round(avg_flow * (elapsed / 60.0), 2)

            if flow_verified and moisture_verified:
                cycle.status = "Completed"
                cycle.verification_notes = (
                    f"Verified via flow sensor ({avg_flow:.2f} L/min avg) and floor moisture rise (+{moisture_delta:.1f}%)."
                )
                device.users_since_last_clean = 0
                self._auto_resolve_alert(db, device.id, "cleaning_failure")
            else:
                reasons = []
                if not flow_verified:
                    reasons.append(f"Water flow sensor read {avg_flow:.2f} L/min (expected >= 0.5 L/min)")
                if not moisture_verified:
                    reasons.append(
                        f"Floor moisture delta +{moisture_delta:.1f}% did not confirm wash coverage"
                    )
                cycle.status = "Failed"
                cycle.failure_reason = "; ".join(reasons)
                cycle.verification_notes = "Post-cleaning sensor verification failed."
                self._ensure_active_alert(
                    db,
                    device.id,
                    "cleaning_failure",
                    "critical",
                    f"Cleaning verification failed: {cycle.failure_reason}",
                )

            # Reset simulated fault flag after verification check
            if device.operation_mode == "simulation":
                simulation_provider.set_force_flow_fault(device.id, False)
            self._active_cleanings.pop(device.id, None)

    def _evaluate_odor_control(
        self,
        db: Session,
        device: Device,
        config: AutomationConfig,
        gas_ppm: float,
    ) -> None:
        if device.emergency_stop:
            return
        provider = self.get_provider(device)
        fan_on = bool((device.actuator_state or {}).get("exhaust_fan", False))

        if gas_ppm >= config.gas_threshold_ppm:
            self._ensure_active_alert(
                db,
                device.id,
                "high_gas",
                "warning" if gas_ppm < 500 else "critical",
                f"MQ-135 detected elevated odor/ammonia ({gas_ppm:.0f} ppm >= {config.gas_threshold_ppm:.0f} ppm).",
            )
            if config.auto_ventilation_enabled and not fan_on:
                provider.set_actuator(device.id, "exhaust_fan", True)
                if device.operation_mode == "hardware":
                    mqtt_manager.publish_command(device.id, {"actuator": "exhaust_fan", "state": True})
            if config.auto_freshener_enabled and gas_ppm >= config.air_freshener_ppm:
                provider.set_actuator(device.id, "dispenser_servo", True)
                if device.operation_mode == "hardware":
                    mqtt_manager.publish_command(device.id, {"actuator": "dispenser_servo", "state": True})
        elif gas_ppm < config.gas_threshold_ppm * 0.75:
            self._auto_resolve_alert(db, device.id, "high_gas")
            if config.auto_ventilation_enabled and fan_on:
                provider.set_actuator(device.id, "exhaust_fan", False)
                if device.operation_mode == "hardware":
                    mqtt_manager.publish_command(device.id, {"actuator": "exhaust_fan", "state": False})

    def _evaluate_sensor_health(self, db: Session, device: Device) -> None:
        faults = [k for k, v in (device.sensor_health or {}).items() if v != "ok"]
        if faults:
            self._ensure_active_alert(
                db,
                device.id,
                "sensor_fault",
                "critical",
                f"Sensor malfunction reported on: {', '.join(faults)}.",
            )
        else:
            self._auto_resolve_alert(db, device.id, "sensor_fault")

    def check_device_heartbeats(self, db: Session) -> None:
        """Marks hardware devices offline and raises sensor_fault if heartbeat times out."""
        now = _utcnow()
        devices = db.query(Device).all()
        for dev in devices:
            if dev.operation_mode != "hardware":
                continue
            cfg = db.query(AutomationConfig).filter(AutomationConfig.device_id == dev.id).first()
            timeout_sec = cfg.sensor_heartbeat_timeout_sec if cfg else 30
            age = (now - dev.last_heartbeat).total_seconds()
            if age > timeout_sec:
                if dev.is_online:
                    dev.is_online = False
                self._ensure_active_alert(
                    db,
                    dev.id,
                    "sensor_fault",
                    "critical",
                    f"ESP32 heartbeat timeout ({int(age)}s > {timeout_sec}s). Device disconnected.",
                )
        db.commit()

    def _ensure_active_alert(
        self,
        db: Session,
        device_id: str,
        alert_type: str,
        severity: str,
        message: str,
    ) -> None:
        existing = (
            db.query(Alert)
            .filter(
                Alert.device_id == device_id,
                Alert.alert_type == alert_type,
                Alert.status != "resolved",
            )
            .first()
        )
        if existing:
            existing.message = message
            existing.severity = severity
        else:
            db.add(
                Alert(
                    device_id=device_id,
                    alert_type=alert_type,
                    severity=severity,
                    message=message,
                    status="active",
                )
            )

    def _auto_resolve_alert(self, db: Session, device_id: str, alert_type: str) -> None:
        active = (
            db.query(Alert)
            .filter(
                Alert.device_id == device_id,
                Alert.alert_type == alert_type,
                Alert.status != "resolved",
            )
            .all()
        )
        now = _utcnow()
        for al in active:
            al.status = "resolved"
            al.resolved_at = now
            al.resolved_by = "automation"


automation_engine = AutomationEngine()

