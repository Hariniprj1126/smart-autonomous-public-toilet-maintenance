"""Usage analytics, peak-hour analysis, and cleaning frequency router."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import CleaningCycle, OccupancyEvent

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@router.get("/usage")
def get_usage_analytics(
    device_id: str = settings.DEFAULT_DEVICE_ID,
    days: int = Query(default=14, ge=1, le=90),
    db: Session = Depends(get_db),
):
    now = _utcnow()
    since = now - timedelta(days=days)
    events = (
        db.query(OccupancyEvent)
        .filter(
            OccupancyEvent.device_id == device_id,
            OccupancyEvent.event_type == "entry",
            OccupancyEvent.timestamp >= since,
        )
        .all()
    )
    cleanings = (
        db.query(CleaningCycle)
        .filter(
            CleaningCycle.device_id == device_id,
            CleaningCycle.started_at >= since,
        )
        .all()
    )

    if events:
        df_ev = pd.DataFrame([{"timestamp": e.timestamp} for e in events])
        df_ev["date"] = df_ev["timestamp"].dt.strftime("%Y-%m-%d")
        df_ev["hour"] = df_ev["timestamp"].dt.hour
        df_ev["week"] = df_ev["timestamp"].dt.strftime("%Y-W%W")

        daily_counts = df_ev.groupby("date").size().reset_index(name="users").sort_values("date")
        daily_usage = daily_counts.to_dict(orient="records")

        hourly_counts = df_ev.groupby("hour").size().reindex(range(24), fill_value=0)
        peak_hours = [
            {"hour": f"{h:02d}:00", "hour_num": h, "users": int(hourly_counts[h])}
            for h in range(24)
        ]
        peak_hour_num = int(hourly_counts.idxmax())
        peak_hour_label = f"{peak_hour_num:02d}:00 - {(peak_hour_num + 1) % 24:02d}:00"

        weekly_counts = df_ev.groupby("week").size().reset_index(name="users").sort_values("week")
        weekly_trends = weekly_counts.to_dict(orient="records")
        total_period_users = int(len(df_ev))
        avg_daily_users = round(total_period_users / max(1, len(daily_usage)), 1)
    else:
        daily_usage = []
        peak_hours = [{"hour": f"{h:02d}:00", "hour_num": h, "users": 0} for h in range(24)]
        peak_hour_label = "N/A"
        weekly_trends = []
        total_period_users = 0
        avg_daily_users = 0.0

    # Cleaning frequency by day
    if cleanings:
        df_cl = pd.DataFrame(
            [{"timestamp": c.started_at, "status": c.status} for c in cleanings]
        )
        df_cl["date"] = df_cl["timestamp"].dt.strftime("%Y-%m-%d")
        cl_daily = (
            df_cl.groupby(["date", "status"]).size().unstack(fill_value=0).reset_index()
        )
        cleaning_frequency = []
        for _, row in cl_daily.sort_values("date").iterrows():
            cleaning_frequency.append(
                {
                    "date": row["date"],
                    "completed": int(row.get("Completed", 0)),
                    "failed": int(row.get("Failed", 0)),
                    "total": int(row.get("Completed", 0) + row.get("Failed", 0)),
                }
            )
    else:
        cleaning_frequency = []

    monthly_projection = int(round(avg_daily_users * 30))

    return {
        "device_id": device_id,
        "window_days": days,
        "summary": {
            "total_users_window": total_period_users,
            "avg_daily_users": avg_daily_users,
            "monthly_projected_users": monthly_projection,
            "peak_hour_window": peak_hour_label,
            "total_cleanings_window": len(cleanings),
        },
        "daily_usage": daily_usage,
        "weekly_trends": weekly_trends,
        "peak_hours": peak_hours,
        "cleaning_frequency": cleaning_frequency,
    }

