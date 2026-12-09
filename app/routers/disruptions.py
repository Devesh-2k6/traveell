"""Disruptions and Notifications API router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.domain import Notification, Traveller
from app.models.exceptions import AuthorizationError, NotFoundError
from app.repositories.repos import DisruptionRepository, NotificationRepository, TripRepository
from app.schemas.schemas import DisruptionOut, NotificationOut
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api", tags=["Disruptions & Notifications"])


@router.get("/disruptions", response_model=list[DisruptionOut])
def list_disruptions(
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repo = DisruptionRepository(db)
    if current_user.role == "ADMIN":
        return repo.list_active()
    return repo.list_for_traveller(current_user.traveller_id)


@router.get("/disruptions/{disruption_id}", response_model=DisruptionOut)
def get_disruption(
    disruption_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    d = DisruptionRepository(db).get_by_id(disruption_id)
    if not d:
        raise NotFoundError("Disruption", disruption_id)
    trip = TripRepository(db).get_by_id(d.trip_id)
    if trip and trip.traveller_id != current_user.traveller_id and current_user.role != "ADMIN":
        raise AuthorizationError("Not authorized")
    return d


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return NotificationRepository(db).list_by_traveller(current_user.traveller_id)


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.get(Notification, notification_id)
    if not notif:
        raise NotFoundError("Notification", notification_id)
    if notif.traveller_id != current_user.traveller_id and current_user.role != "ADMIN":
        raise AuthorizationError("Not authorized")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return notif
