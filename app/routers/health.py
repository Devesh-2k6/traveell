"""Health check endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.analytics_service import AnalyticsService

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Verify database connectivity and return application uptime."""
    db.execute(text("SELECT 1"))
    metrics = AnalyticsService(db).compute_metrics()
    return {
        "status": "healthy",
        "database": "connected",
        "application_uptime_pct": metrics["application_uptime_pct"],
    }
