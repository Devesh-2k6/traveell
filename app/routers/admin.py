"""Admin & Metrics API router."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.domain import Traveller
from app.schemas.schemas import DisruptionInjectRequest, DisruptionOut, MetricsOut
from app.services.analytics_service import AnalyticsService
from app.services.auth_service import require_admin
from app.services.disruption_service import DisruptionMonitor

router = APIRouter(tags=["Admin & Metrics"])


class ProviderSettingsUpdate(BaseModel):
    airline_provider: str
    hotel_provider: str
    activity_provider: str


@router.get("/api/metrics", response_model=MetricsOut)
def get_metrics(db: Session = Depends(get_db)):
    """Compute and return all 10 M1-M4 KPIs."""
    return AnalyticsService(db).compute_metrics()


@router.post("/api/admin/disruptions/inject", response_model=DisruptionOut, status_code=201)
def inject_disruption(
    payload: DisruptionInjectRequest,
    _admin: Traveller = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Manually inject a disruption event (Admin only) and trigger impact analysis + notifications."""
    return DisruptionMonitor(db).record_disruption(
        trip_id=payload.trip_id,
        booking_id=payload.booking_id,
        disruption_type=payload.disruption_type,
        delay_minutes=payload.delay_minutes,
        description=payload.description,
        source="MANUAL_ADMIN",
    )


@router.get("/api/admin/providers")
def get_providers(_admin: Traveller = Depends(require_admin)) -> dict:
    s = get_settings()
    return {
        "airline_provider": s.AIRLINE_PROVIDER,
        "hotel_provider": s.HOTEL_PROVIDER,
        "activity_provider": s.ACTIVITY_PROVIDER,
    }


@router.put("/api/admin/providers")
def update_providers(
    payload: ProviderSettingsUpdate,
    _admin: Traveller = Depends(require_admin),
) -> dict:
    s = get_settings()
    s.AIRLINE_PROVIDER = payload.airline_provider
    s.HOTEL_PROVIDER = payload.hotel_provider
    s.ACTIVITY_PROVIDER = payload.activity_provider
    return {
        "airline_provider": s.AIRLINE_PROVIDER,
        "hotel_provider": s.HOTEL_PROVIDER,
        "activity_provider": s.ACTIVITY_PROVIDER,
    }
