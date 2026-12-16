"""AI Predictive Maintenance & Anomaly Detection Engine using Pandas and Scikit-learn."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sqlalchemy.orm import Session

from app.models import (
    AutomationConfig,
    CleaningCycle,
    Device,
    OccupancyEvent,
    SensorReading,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class PredictiveMaintenanceAI:
    """Trains lightweight ML models on historical SQL telemetry for real-time predictions."""

    def analyze(self, db: Session, device_id: str) -> dict[str, Any]:
        device = db.query(Device).filter(Device.id == device_id).first()
        config = db.query(AutomationConfig).filter(AutomationConfig.device_id == device_id).first()
        if not device or not config:
            return {"error": f"Device {device_id} not found"}

        since = _utcnow() - timedelta(days=14)
        readings = (
            db.query(SensorReading)
            .filter(SensorReading.device_id == device_id, SensorReading.timestamp >= since)
            .order_by(SensorReading.timestamp.asc())
            .all()
        )
        events = (
            db.query(OccupancyEvent)
            .filter(OccupancyEvent.device_id == device_id, OccupancyEvent.timestamp >= since)
            .order_by(OccupancyEvent.timestamp.asc())
            .all()
        )
        cleanings = (
            db.query(CleaningCycle)
            .filter(CleaningCycle.device_id == device_id, CleaningCycle.started_at >= since)
            .order_by(CleaningCycle.started_at.asc())
            .all()
        )

        usage_forecast = self._predict_hourly_usage(events)
        cleaning_prediction = self._predict_next_cleaning(device, config, readings, usage_forecast)
        anomalies = self._detect_anomalies(readings)
        efficiency = self._compute_cleaning_efficiency(cleanings)
        recommendations = self._generate_recommendations(
            device, config, readings, cleaning_prediction, anomalies, efficiency
        )

        return {
            "device_id": device_id,
            "generated_at": _utcnow().isoformat(),
            "model_metadata": {
                "usage_model": "RandomForestRegressor (hourly traffic features)",
                "anomaly_model": "IsolationForest (multivariate sensor telemetry)",
                "training_samples": len(readings),
            },
            "cleaning_prediction": cleaning_prediction,
            "usage_predictions_next_12h": usage_forecast,
            "anomalies": anomalies,
            "cleaning_efficiency": efficiency,
            "recommendations": recommendations,
        }

    def _predict_hourly_usage(self, events: list[OccupancyEvent]) -> list[dict[str, Any]]:
        now = _utcnow().replace(minute=0, second=0, microsecond=0)
        entry_rows = [
            {"timestamp": e.timestamp, "entries": 1}
            for e in events
            if e.event_type == "entry"
        ]

        if len(entry_rows) >= 24:
            df = pd.DataFrame(entry_rows)
            df["hour_bucket"] = df["timestamp"].dt.floor("h")
            hourly = df.groupby("hour_bucket")["entries"].sum().reset_index()
            hourly["hour"] = hourly["hour_bucket"].dt.hour
            hourly["dow"] = hourly["hour_bucket"].dt.dayofweek
            hourly["is_weekend"] = (hourly["dow"] >= 5).astype(int)
            hourly["sin_hour"] = np.sin(2 * np.pi * hourly["hour"] / 24.0)
            hourly["cos_hour"] = np.cos(2 * np.pi * hourly["hour"] / 24.0)

            features = ["hour", "dow", "is_weekend", "sin_hour", "cos_hour"]
            X = hourly[features]
            y = hourly["entries"]

            model = RandomForestRegressor(n_estimators=60, max_depth=8, random_state=42)
            model.fit(X, y)

            future_rows = []
            for offset in range(1, 13):
                ts = now + timedelta(hours=offset)
                h = ts.hour
                d = ts.weekday()
                future_rows.append(
                    {
                        "timestamp": ts,
                        "hour": h,
                        "dow": d,
                        "is_weekend": int(d >= 5),
                        "sin_hour": float(np.sin(2 * np.pi * h / 24.0)),
                        "cos_hour": float(np.cos(2 * np.pi * h / 24.0)),
                    }
                )
            future_df = pd.DataFrame(future_rows)
            preds = model.predict(future_df[features])

            return [
                {
                    "hour_label": row["timestamp"].strftime("%H:00"),
                    "timestamp": row["timestamp"].isoformat(),
                    "predicted_users": max(0, int(round(float(pred)))),
                    "confidence": 0.86 if len(hourly) > 72 else 0.72,
                }
                for row, pred in zip(future_rows, preds)
            ]

        # Fallback profile when insufficient historical rows exist
        baseline_curve = {
            0: 1, 1: 0, 2: 0, 3: 0, 4: 1, 5: 2, 6: 4, 7: 7,
            8: 11, 9: 14, 10: 12, 11: 10, 12: 15, 13: 14, 14: 11, 15: 9,
            16: 10, 17: 13, 18: 15, 19: 12, 20: 9, 21: 6, 22: 4, 23: 2,
        }
        return [
            {
                "hour_label": (now + timedelta(hours=i)).strftime("%H:00"),
                "timestamp": (now + timedelta(hours=i)).isoformat(),
                "predicted_users": baseline_curve[(now + timedelta(hours=i)).hour],
                "confidence": 0.60,
            }
            for i in range(1, 13)
        ]

    def _predict_next_cleaning(
        self,
        device: Device,
        config: AutomationConfig,
        readings: list[SensorReading],
        usage_forecast: list[dict[str, Any]],
    ) -> dict[str, Any]:
        remaining_uses = max(0, config.usage_cleaning_threshold - device.users_since_last_clean)
        next_hour_rate = max(1, usage_forecast[0]["predicted_users"] if usage_forecast else 6)

        # Estimate minutes until usage threshold reached
        estimated_minutes_usage = int(round((remaining_uses / next_hour_rate) * 60))

        # Estimate odor trend slope from last 15 readings
        latest_gas = readings[-1].gas_ppm if readings else 130.0
        gas_slope_per_min = 0.0
        if len(readings) >= 5:
            tail = readings[-15:]
            t0 = tail[0].timestamp
            xs = np.array([(r.timestamp - t0).total_seconds() / 60.0 for r in tail])
            ys = np.array([r.gas_ppm for r in tail])
            if np.ptp(xs) > 0.1:
                gas_slope_per_min = float(np.polyfit(xs, ys, 1)[0])

        if latest_gas >= config.gas_threshold_ppm:
            estimated_minutes_odor = 0
        elif gas_slope_per_min > 1.0:
            estimated_minutes_odor = int(round((config.gas_threshold_ppm - latest_gas) / gas_slope_per_min))
        else:
            estimated_minutes_odor = 999

        eta_minutes = max(0, min(estimated_minutes_usage, estimated_minutes_odor))
        if remaining_uses == 0:
            urgency = "immediate"
            reason = "Usage threshold reached; awaiting zero occupancy"
        elif estimated_minutes_odor <= 15:
            urgency = "high"
            reason = "Rising MQ-135 odor trend approaching threshold"
        elif eta_minutes <= 35:
            urgency = "medium"
            reason = f"~{remaining_uses} users remaining before scheduled wash"
        else:
            urgency = "low"
            reason = "Normal operating hygiene margin"

        predicted_time = (_utcnow() + timedelta(minutes=eta_minutes)).isoformat()
        return {
            "eta_minutes": eta_minutes,
            "predicted_at": predicted_time,
            "users_since_last_clean": device.users_since_last_clean,
            "usage_threshold": config.usage_cleaning_threshold,
            "remaining_uses_before_clean": remaining_uses,
            "gas_trend_ppm_per_min": round(gas_slope_per_min, 2),
            "urgency": urgency,
            "reason": reason,
        }

    def _detect_anomalies(self, readings: list[SensorReading]) -> dict[str, Any]:
        if len(readings) < 20:
            return {"anomaly_score": 0.0, "is_anomalous": False, "events": []}

        df = pd.DataFrame(
            [
                {
                    "id": r.id,
                    "timestamp": r.timestamp,
                    "gas_ppm": r.gas_ppm,
                    "water_tank_pct": r.water_tank_pct,
                    "dustbin_fill_pct": r.dustbin_fill_pct,
                    "floor_moisture_pct": r.floor_moisture_pct,
                    "water_flow_lpm": r.water_flow_lpm,
                    "temperature_c": r.temperature_c,
                }
                for r in readings[-400:]
            ]
        )
        feature_cols = [
            "gas_ppm",
            "water_tank_pct",
            "dustbin_fill_pct",
            "floor_moisture_pct",
            "water_flow_lpm",
            "temperature_c",
        ]
        iso = IsolationForest(contamination=0.05, random_state=42)
        labels = iso.fit_predict(df[feature_cols])
        scores = iso.decision_function(df[feature_cols])

        df["anomaly"] = labels == -1
        df["score"] = scores

        anomalous_rows = df[df["anomaly"]].tail(8)
        events = []
        for _, row in anomalous_rows.iterrows():
            reasons = []
            if row["gas_ppm"] > 380:
                reasons.append(f"Gas spike ({row['gas_ppm']:.0f} ppm)")
            if row["floor_moisture_pct"] > 70 and row["water_flow_lpm"] == 0:
                reasons.append(f"Unexpected wet floor ({row['floor_moisture_pct']:.0f}%)")
            if row["water_tank_pct"] < 20:
                reasons.append(f"Critical tank depletion ({row['water_tank_pct']:.0f}%)")
            if row["dustbin_fill_pct"] > 85:
                reasons.append(f"Bin overflow risk ({row['dustbin_fill_pct']:.0f}%)")
            if not reasons:
                reasons.append("Multivariate sensor pattern deviation")
            events.append(
                {
                    "reading_id": int(row["id"]),
                    "timestamp": row["timestamp"].isoformat(),
                    "severity": "high" if row["score"] < -0.12 else "medium",
                    "score": round(float(row["score"]), 4),
                    "description": "; ".join(reasons),
                }
            )

        latest_score = float(df["score"].iloc[-1])
        latest_anomalous = bool(df["anomaly"].iloc[-1])
        return {
            "latest_score": round(latest_score, 4),
            "is_anomalous": latest_anomalous,
            "total_detected_window": int(df["anomaly"].sum()),
            "events": list(reversed(events)),
        }

    def _compute_cleaning_efficiency(self, cleanings: list[CleaningCycle]) -> dict[str, Any]:
        if not cleanings:
            return {
                "total_cycles": 0,
                "success_rate_pct": 100.0,
                "avg_duration_sec": 0.0,
                "avg_water_liters": 0.0,
                "verified_rate_pct": 100.0,
            }

        completed = [c for c in cleanings if c.status == "Completed"]
        failed = [c for c in cleanings if c.status == "Failed"]
        finished_count = len(completed) + len(failed)
        success_rate = (len(completed) / finished_count * 100.0) if finished_count else 100.0
        verified = [c for c in completed if c.flow_verified and c.moisture_verified]
        verified_rate = (len(verified) / len(completed) * 100.0) if completed else 100.0
        avg_dur = float(np.mean([c.duration_seconds for c in completed])) if completed else 0.0
        avg_water = float(np.mean([c.water_used_liters for c in completed])) if completed else 0.0

        return {
            "total_cycles": len(cleanings),
            "completed_cycles": len(completed),
            "failed_cycles": len(failed),
            "success_rate_pct": round(success_rate, 1),
            "verified_rate_pct": round(verified_rate, 1),
            "avg_duration_sec": round(avg_dur, 1),
            "avg_water_liters": round(avg_water, 2),
        }

    def _generate_recommendations(
        self,
        device: Device,
        config: AutomationConfig,
        readings: list[SensorReading],
        cleaning_pred: dict[str, Any],
        anomalies: dict[str, Any],
        efficiency: dict[str, Any],
    ) -> list[dict[str, str]]:
        recs: list[dict[str, str]] = []
        latest = readings[-1] if readings else None

        if latest and latest.water_tank_pct <= config.low_water_threshold_pct + 10:
            recs.append(
                {
                    "priority": "high",
                    "category": "Water Supply",
                    "title": "Schedule Water Tank Refill",
                    "detail": f"Tank level is at {latest.water_tank_pct:.1f}%. Refill before dropping below {config.low_water_threshold_pct:.0f}% lock threshold.",
                }
            )
        if latest and latest.dustbin_fill_pct >= config.dustbin_full_threshold_pct - 10:
            recs.append(
                {
                    "priority": "high",
                    "category": "Waste Collection",
                    "title": "Dispatch Waste Collection",
                    "detail": f"Dustbin is {latest.dustbin_fill_pct:.1f}% full. Empty soon to prevent overflow.",
                }
            )
        if cleaning_pred["urgency"] in ("immediate", "high"):
            recs.append(
                {
                    "priority": "medium",
                    "category": "Sanitation",
                    "title": "Upcoming Autonomous Wash",
                    "detail": cleaning_pred["reason"],
                }
            )
        if efficiency.get("success_rate_pct", 100.0) < 90.0:
            recs.append(
                {
                    "priority": "high",
                    "category": "Hardware Reliability",
                    "title": "Inspect Pump & Flow Verification",
                    "detail": f"Cleaning success rate dropped to {efficiency['success_rate_pct']}%. Check pump relay and water flow sensor.",
                }
            )
        if anomalies.get("is_anomalous"):
            recs.append(
                {
                    "priority": "high",
                    "category": "Anomaly Detection",
                    "title": "Investigate Abnormal Telemetry",
                    "detail": "IsolationForest flagged the latest sensor vector as anomalous.",
                }
            )
        if any(v != "ok" for v in (device.sensor_health or {}).values()):
            faulty = [k for k, v in device.sensor_health.items() if v != "ok"]
            recs.append(
                {
                    "priority": "critical",
                    "category": "Sensor Diagnostics",
                    "title": "Sensor Fault Detected",
                    "detail": f"Check wiring/power for: {', '.join(faulty)}.",
                }
            )

        if not recs:
            recs.append(
                {
                    "priority": "info",
                    "category": "Optimal Operation",
                    "title": "System Running Nominally",
                    "detail": "All sensors, water reserves, air quality, and AI hygiene baselines are within optimal operating bounds.",
                }
            )
        return recs


ai_engine = PredictiveMaintenanceAI()

