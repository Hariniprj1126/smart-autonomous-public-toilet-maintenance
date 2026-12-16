"""Hardware abstraction interface and stateful physical restroom simulator."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import random
from typing import Any


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@dataclass
class ActuatorState:
    water_pump: bool = False
    exhaust_fan: bool = False
    dispenser_servo: bool = False
    buzzer: bool = False

    def to_dict(self) -> dict[str, bool]:
        return {
            "water_pump": self.water_pump,
            "exhaust_fan": self.exhaust_fan,
            "dispenser_servo": self.dispenser_servo,
            "buzzer": self.buzzer,
        }


class HardwareInterface(ABC):
    """Abstract interface separating hardware/simulation I/O from automation logic."""

    @abstractmethod
    def read_telemetry(self, device_id: str) -> dict[str, Any] | None:
        pass

    @abstractmethod
    def set_actuator(self, device_id: str, actuator: str, state: bool) -> None:
        pass

    @abstractmethod
    def get_actuators(self, device_id: str) -> dict[str, bool]:
        pass


@dataclass
class SimulatedDeviceState:
    device_id: str
    occupied: bool = False
    occupancy_count_inside: int = 0
    pending_entries: int = 0
    pending_exits: int = 0
    occupancy_ticks_left: int = 0
    gas_ppm: float = 128.0
    water_tank_pct: float = 84.0
    dustbin_fill_pct: float = 28.0
    floor_moisture_pct: float = 16.0
    water_leakage: bool = False
    temperature_c: float = 24.4
    humidity_pct: float = 52.0
    force_flow_fault: bool = False
    actuators: ActuatorState = field(default_factory=ActuatorState)
    sensor_health: dict[str, str] = field(
        default_factory=lambda: {
            "pir": "ok",
            "ir_entry": "ok",
            "ir_exit": "ok",
            "mq135": "ok",
            "ultrasonic_tank": "ok",
            "ultrasonic_bin": "ok",
            "moisture": "ok",
            "leakage": "ok",
            "flow_sensor": "ok",
        }
    )


class SimulationProvider(HardwareInterface):
    """Realistic stateful physics simulator for testing without ESP32 hardware."""

    def __init__(self) -> None:
        self._devices: dict[str, SimulatedDeviceState] = {}
        self._rng = random.Random(101)

    def _get(self, device_id: str) -> SimulatedDeviceState:
        if device_id not in self._devices:
            self._devices[device_id] = SimulatedDeviceState(device_id=device_id)
        return self._devices[device_id]

    def set_actuator(self, device_id: str, actuator: str, state: bool) -> None:
        dev = self._get(device_id)
        if hasattr(dev.actuators, actuator):
            setattr(dev.actuators, actuator, bool(state))

    def get_actuators(self, device_id: str) -> dict[str, bool]:
        return self._get(device_id).actuators.to_dict()

    def set_force_flow_fault(self, device_id: str, fail: bool) -> None:
        self._get(device_id).force_flow_fault = fail

    def apply_scenario(self, device_id: str, scenario: str) -> dict[str, Any]:
        dev = self._get(device_id)
        if scenario == "person_enter":
            dev.occupancy_count_inside += 1
            dev.occupied = True
            dev.pending_entries += 1
            dev.occupancy_ticks_left = 10
        elif scenario == "person_exit":
            if dev.occupancy_count_inside > 0:
                dev.occupancy_count_inside -= 1
                dev.pending_exits += 1
            dev.occupied = dev.occupancy_count_inside > 0
            dev.occupancy_ticks_left = 0 if not dev.occupied else dev.occupancy_ticks_left
        elif scenario == "odor_spike":
            dev.gas_ppm = 490.0
        elif scenario == "low_water":
            dev.water_tank_pct = 12.0
        elif scenario == "refill_water":
            dev.water_tank_pct = 96.0
            dev.water_leakage = False
        elif scenario == "dustbin_full":
            dev.dustbin_fill_pct = 92.0
        elif scenario == "empty_dustbin":
            dev.dustbin_fill_pct = 6.0
        elif scenario == "water_leak":
            dev.water_leakage = True
            dev.floor_moisture_pct = max(dev.floor_moisture_pct, 78.0)
        elif scenario == "sensor_fault":
            dev.sensor_health["mq135"] = "fault"
            dev.sensor_health["ultrasonic_tank"] = "fault"
        elif scenario == "normal":
            dev.occupied = False
            dev.occupancy_count_inside = 0
            dev.occupancy_ticks_left = 0
            dev.water_leakage = False
            dev.force_flow_fault = False
            dev.gas_ppm = 120.0
            dev.floor_moisture_pct = 15.0
            for key in dev.sensor_health:
                dev.sensor_health[key] = "ok"
        return {"device_id": device_id, "scenario": scenario, "applied_at": _utcnow().isoformat()}

    def read_telemetry(self, device_id: str) -> dict[str, Any]:
        dev = self._get(device_id)

        # Stochastic pedestrian entry/exit simulation
        if dev.occupied:
            dev.occupancy_ticks_left -= 1
            if dev.occupancy_ticks_left <= 0:
                exits = dev.occupancy_count_inside
                dev.occupancy_count_inside = 0
                dev.occupied = False
                dev.pending_exits += exits
        else:
            # ~14% chance per tick a visitor enters when unoccupied (door locked while pump runs)
            if not dev.actuators.water_pump and self._rng.random() < 0.14:
                dev.occupancy_count_inside = 1
                dev.occupied = True
                dev.pending_entries += 1
                dev.occupancy_ticks_left = self._rng.randint(3, 7)

        # Odor dynamics (MQ-135)
        if dev.occupied:
            dev.gas_ppm += self._rng.uniform(4.0, 14.0)
        elif dev.actuators.exhaust_fan:
            dev.gas_ppm -= self._rng.uniform(18.0, 32.0)
        else:
            dev.gas_ppm += self._rng.uniform(-3.0, 3.5)

        if dev.actuators.dispenser_servo:
            dev.gas_ppm -= 25.0
            dev.actuators.dispenser_servo = False  # servo returns after spray pulse

        dev.gas_ppm = max(75.0, min(850.0, dev.gas_ppm))

        # Water pump & verification dynamics
        water_flow_lpm = 0.0
        if dev.actuators.water_pump and dev.water_tank_pct > 2.0:
            if not dev.force_flow_fault:
                water_flow_lpm = round(self._rng.uniform(3.2, 4.4), 2)
                dev.water_tank_pct = max(0.0, dev.water_tank_pct - 0.55)
                dev.floor_moisture_pct = min(92.0, dev.floor_moisture_pct + 14.5)
            else:
                # Simulated pump / pipe blockage -> zero flow
                water_flow_lpm = 0.0
        else:
            # Gradual floor evaporation when pump is off and fan is running
            dry_rate = 3.8 if dev.actuators.exhaust_fan else 1.6
            if not dev.water_leakage:
                dev.floor_moisture_pct = max(12.0, dev.floor_moisture_pct - dry_rate)

        # Dustbin gradually fills with usage
        if dev.pending_entries > 0:
            dev.dustbin_fill_pct = min(100.0, dev.dustbin_fill_pct + dev.pending_entries * 1.4)

        entries_delta = dev.pending_entries
        exits_delta = dev.pending_exits
        dev.pending_entries = 0
        dev.pending_exits = 0

        water_tank_cm = round((100.0 - dev.water_tank_pct) * 0.9 + 5.0, 1)
        dustbin_cm = round((100.0 - dev.dustbin_fill_pct) * 0.45 + 4.0, 1)
        dev.temperature_c = round(max(19.0, min(36.0, dev.temperature_c + self._rng.uniform(-0.2, 0.2))), 1)
        dev.humidity_pct = round(max(35.0, min(85.0, dev.humidity_pct + self._rng.uniform(-0.8, 0.8))), 1)

        return {
            "device_id": device_id,
            "occupied": dev.occupied,
            "occupancy_count_inside": dev.occupancy_count_inside,
            "entries_delta": entries_delta,
            "exits_delta": exits_delta,
            "gas_ppm": round(dev.gas_ppm, 1),
            "water_tank_pct": round(dev.water_tank_pct, 1),
            "water_tank_cm": water_tank_cm,
            "dustbin_fill_pct": round(dev.dustbin_fill_pct, 1),
            "dustbin_cm": dustbin_cm,
            "floor_moisture_pct": round(dev.floor_moisture_pct, 1),
            "water_leakage": dev.water_leakage,
            "water_flow_lpm": water_flow_lpm,
            "temperature_c": dev.temperature_c,
            "humidity_pct": dev.humidity_pct,
            "sensor_health": dict(dev.sensor_health),
            "actuator_state": dev.actuators.to_dict(),
            "source": "simulation",
        }


class HardwareRelayProvider(HardwareInterface):
    """Stores live ESP32 telemetry and queues commands for MQTT/HTTP hardware sync."""

    def __init__(self) -> None:
        self._latest_readings: dict[str, dict[str, Any]] = {}
        self._desired_actuators: dict[str, ActuatorState] = {}
        self._command_queues: dict[str, deque[dict[str, Any]]] = {}

    def ingest_hardware_payload(self, payload: dict[str, Any]) -> None:
        device_id = payload["device_id"]
        self._latest_readings[device_id] = payload
        if device_id not in self._desired_actuators:
            self._desired_actuators[device_id] = ActuatorState()

    def read_telemetry(self, device_id: str) -> dict[str, Any] | None:
        return self._latest_readings.get(device_id)

    def set_actuator(self, device_id: str, actuator: str, state: bool) -> None:
        if device_id not in self._desired_actuators:
            self._desired_actuators[device_id] = ActuatorState()
        act = self._desired_actuators[device_id]
        if hasattr(act, actuator):
            setattr(act, actuator, bool(state))
        if device_id not in self._command_queues:
            self._command_queues[device_id] = deque(maxlen=50)
        self._command_queues[device_id].append(
            {"actuator": actuator, "state": bool(state), "timestamp": _utcnow().isoformat()}
        )

    def get_actuators(self, device_id: str) -> dict[str, bool]:
        if device_id not in self._desired_actuators:
            self._desired_actuators[device_id] = ActuatorState()
        return self._desired_actuators[device_id].to_dict()

    def pop_pending_commands(self, device_id: str) -> list[dict[str, Any]]:
        q = self._command_queues.get(device_id)
        if not q:
            return []
        items = list(q)
        q.clear()
        return items


simulation_provider = SimulationProvider()
hardware_provider = HardwareRelayProvider()
