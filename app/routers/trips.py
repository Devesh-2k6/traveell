"""Trips and Itinerary API router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.domain import Traveller
from app.models.exceptions import AuthorizationError, NotFoundError
from app.repositories.repos import TripRepository
from app.schemas.schemas import (
    ItineraryItemCreate,
    ItineraryItemOut,
    ItineraryItemUpdate,
    ItineraryOut,
    TripCreate,
    TripOut,
    TripUpdate,
    ValidationResultOut,
)
from app.services.auth_service import get_current_user
from app.services.cancellation_service import CancellationService
from app.services.itinerary_service import ItineraryService
from app.services.validator import ItineraryValidator

router = APIRouter(prefix="/api/trips", tags=["Trips & Itineraries"])


@router.get("", response_model=list[TripOut])
def list_trips(
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repo = TripRepository(db)
    if current_user.role == "ADMIN":
        return repo.list_all()
    return repo.list_by_traveller(current_user.traveller_id)


@router.post("", response_model=TripOut, status_code=201)
def create_trip(
    data: TripCreate,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ItineraryService(db).create_trip(current_user, data)


@router.get("/{trip_id}", response_model=TripOut)
def get_trip(
    trip_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    trip = TripRepository(db).get_by_id(trip_id)
    if not trip:
        raise NotFoundError("Trip", trip_id)
    if trip.traveller_id != current_user.traveller_id and current_user.role != "ADMIN":
        raise AuthorizationError("Not authorized")
    return trip


@router.put("/{trip_id}", response_model=dict)
def update_trip(
    trip_id: int,
    data: TripUpdate,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    trip, report = ItineraryService(db).update_trip(trip_id, current_user, data)
    return {
        "trip": TripOut.model_validate(trip),
        "validation": ValidationResultOut(
            is_valid=report.is_valid,
            completeness_pct=report.completeness_pct,
            conflicts=report.conflicts,
            warnings=report.warnings,
        ),
    }


@router.get("/{trip_id}/itinerary", response_model=ItineraryOut)
def get_itinerary(
    trip_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    trip = TripRepository(db).get_by_id(trip_id)
    if not trip:
        raise NotFoundError("Trip", trip_id)
    if trip.traveller_id != current_user.traveller_id and current_user.role != "ADMIN":
        raise AuthorizationError("Not authorized")
    if not trip.itinerary:
        raise NotFoundError("Itinerary", trip_id)
    return trip.itinerary


@router.post("/{trip_id}/validate", response_model=ValidationResultOut)
def validate_trip(
    trip_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    trip = TripRepository(db).get_by_id(trip_id)
    if not trip:
        raise NotFoundError("Trip", trip_id)
    if trip.traveller_id != current_user.traveller_id and current_user.role != "ADMIN":
        raise AuthorizationError("Not authorized")
    report = ItineraryValidator(db).validate_trip(trip, persist=True)
    db.commit()
    return ValidationResultOut(
        is_valid=report.is_valid,
        completeness_pct=report.completeness_pct,
        conflicts=report.conflicts,
        warnings=report.warnings,
    )


@router.post("/{trip_id}/items", response_model=dict, status_code=201)
def add_itinerary_item(
    trip_id: int,
    data: ItineraryItemCreate,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item, report = ItineraryService(db).add_item(trip_id, current_user, data)
    return {
        "item": ItineraryItemOut.model_validate(item),
        "validation": ValidationResultOut(
            is_valid=report.is_valid,
            completeness_pct=report.completeness_pct,
            conflicts=report.conflicts,
            warnings=report.warnings,
        ),
    }


@router.put("/{trip_id}/items/{item_id}", response_model=dict)
def update_itinerary_item(
    trip_id: int,
    item_id: int,
    data: ItineraryItemUpdate,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item, report = ItineraryService(db).update_item(trip_id, item_id, current_user, data)
    return {
        "item": ItineraryItemOut.model_validate(item),
        "validation": ValidationResultOut(
            is_valid=report.is_valid,
            completeness_pct=report.completeness_pct,
            conflicts=report.conflicts,
            warnings=report.warnings,
        ),
    }


@router.delete("/{trip_id}/items/{item_id}", response_model=ValidationResultOut)
def delete_itinerary_item(
    trip_id: int,
    item_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = ItineraryService(db).delete_item(trip_id, item_id, current_user)
    return ValidationResultOut(
        is_valid=report.is_valid,
        completeness_pct=report.completeness_pct,
        conflicts=report.conflicts,
        warnings=report.warnings,
    )


@router.post("/{trip_id}/cancel", response_model=dict)
def cancel_trip(
    trip_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    trip, total_refund = CancellationService(db).cancel_trip(trip_id, current_user)
    return {"trip_id": trip.trip_id, "status": trip.status, "total_refund": total_refund}
