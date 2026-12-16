"""AI predictive maintenance and anomaly insights router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.predictor import ai_engine
from app.config import settings
from app.database import get_db

router = APIRouter(prefix="/ai", tags=["AI Insights"])


@router.get("/insights")
def get_ai_insights(
    device_id: str = settings.DEFAULT_DEVICE_ID,
    db: Session = Depends(get_db),
):
    result = ai_engine.analyze(db, device_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result

