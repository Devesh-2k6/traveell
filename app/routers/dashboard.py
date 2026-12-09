"""Traveller Dashboard summary API router."""

from datetime import date, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.domain import Traveller, utcnow
from app.models.state_machines import BookingStatus, TripStatus
from app.repositories.repos import DisruptionRepository, TripRepository
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard(
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    trips = TripRepository(db).list_by_traveller(current_user.traveller_id)
    disruptions = DisruptionRepository(db).list_for_traveller(current_user.traveller_id)
    active_alerts = [d for d in disruptions if not d.is_resolved]

    today = date.today()
    now = utcnow()
    upcoming_trips = []
    upcoming_deadlines = []

    for t in trips:
        if t.status != TripStatus.CANCELLED.value and t.end_date >= today:
            days_to_dep = (t.start_date - today).days
            total_actual = sum(float(e.actual_amount) for e in t.expenses)
            upcoming_trips.append(
                {
                    "trip_id": t.trip_id,
                    "title": t.title,
                    "start_date": t.start_date.isoformat(),
                    "end_date": t.end_date.isoformat(),
                    "travel_duration": t.travel_duration,
                    "days_to_departure": max(0, days_to_dep),
                    "budget": float(t.budget),
                    "spent": round(total_actual, 2),
                    "budget_pct": min(100.0, round((total_actual / float(t.budget)) * 100.0, 1)) if float(t.budget) > 0 else 0.0,
                    "status": t.status,
                }
            )
        for b in t.bookings:
            if b.booking_status == BookingStatus.CONFIRMED.value and now <= b.cancellation_deadline <= now + timedelta(days=7):
                upcoming_deadlines.append(
                    {
                        "booking_id": b.booking_id,
                        "trip_id": t.trip_id,
                        "title": b.title,
                        "cancellation_deadline": b.cancellation_deadline.isoformat(),
                    }
                )

    return {
        "upcoming_trips": upcoming_trips,
        "active_alerts_count": len(active_alerts),
        "upcoming_deadlines": upcoming_deadlines,
    }
