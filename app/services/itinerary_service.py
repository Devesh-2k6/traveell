"""Trip and Itinerary management service with automatic validation."""

from datetime import datetime
from sqlalchemy.orm import Session

from app.models.domain import ChangeRequestLog, Itinerary, ItineraryItem, Traveller, Trip
from app.models.exceptions import AuthorizationError, DomainError, NotFoundError, ValidationConflictError
from app.repositories.repos import DestinationRepository, ItineraryRepository, TripRepository
from app.schemas.schemas import ItineraryItemCreate, ItineraryItemUpdate, TripCreate, TripUpdate
from app.services.validator import ItineraryValidator, ValidationReport


class ItineraryService:
    """Coordinates Trip, Itinerary, and ItineraryItem lifecycle with consistency checks."""

    def __init__(self, db: Session):
        self.db = db
        self.trip_repo = TripRepository(db)
        self.itin_repo = ItineraryRepository(db)
        self.dest_repo = DestinationRepository(db)
        self.validator = ItineraryValidator(db)

    def _get_authorized_trip(self, trip_id: int, user: Traveller) -> Trip:
        trip = self.trip_repo.get_by_id(trip_id)
        if not trip:
            raise NotFoundError("Trip", trip_id)
        if trip.traveller_id != user.traveller_id and user.role != "ADMIN":
            raise AuthorizationError("You do not have access to this trip")
        return trip

    def create_trip(self, user: Traveller, data: TripCreate) -> Trip:
        if data.end_date < data.start_date:
            raise DomainError("end_date must be on or after start_date", status_code=400)
        dest = self.dest_repo.get_by_id(data.destination_id)
        if not dest:
            raise NotFoundError("Destination", data.destination_id)

        trip = Trip(
            traveller_id=user.traveller_id,
            destination_id=data.destination_id,
            title=data.title,
            start_date=data.start_date,
            end_date=data.end_date,
            budget=data.budget,
            notes=data.notes,
        )
        self.trip_repo.save(trip)
        itinerary = Itinerary(trip_id=trip.trip_id, completeness_pct=0.0, is_consistent=True)
        self.db.add(itinerary)
        self.db.commit()
        self.db.refresh(trip)
        return trip

    def update_trip(self, trip_id: int, user: Traveller, data: TripUpdate) -> tuple[Trip, ValidationReport]:
        trip = self._get_authorized_trip(trip_id, user)
        if data.title is not None:
            trip.title = data.title
        if data.start_date is not None:
            trip.start_date = data.start_date
        if data.end_date is not None:
            trip.end_date = data.end_date
        if trip.end_date < trip.start_date:
            self.db.add(ChangeRequestLog(trip_id=trip_id, change_type="TRIP_UPDATE", success=False, message="Invalid dates"))
            self.db.commit()
            raise DomainError("end_date must be >= start_date", status_code=400)
        if data.budget is not None:
            trip.budget = data.budget
        if data.notes is not None:
            trip.notes = data.notes

        report = self.validator.validate_trip(trip, persist=True)
        self.db.add(
            ChangeRequestLog(
                trip_id=trip_id,
                change_type="TRIP_UPDATE",
                success=report.is_valid,
                message="OK" if report.is_valid else "; ".join(report.conflicts),
            )
        )
        self.db.commit()
        return trip, report

    def add_item(self, trip_id: int, user: Traveller, data: ItineraryItemCreate) -> tuple[ItineraryItem, ValidationReport]:
        trip = self._get_authorized_trip(trip_id, user)
        if data.end_time <= data.start_time:
            raise DomainError("end_time must be after start_time", status_code=400)
        if data.start_time.date() < trip.start_date or data.end_time.date() > trip.end_date:
            self.db.add(
                ChangeRequestLog(
                    trip_id=trip_id,
                    change_type="ADD_ITEM",
                    success=False,
                    message="Item dates outside trip dates",
                )
            )
            self.db.commit()
            raise ValidationConflictError(
                "Itinerary item dates must fall within trip dates",
                conflicts=[f"Item dates {data.start_time.date()}..{data.end_time.date()} outside {trip.start_date}..{trip.end_date}"],
            )

        day_number = (data.start_time.date() - trip.start_date).days + 1
        itinerary = trip.itinerary
        if itinerary is None:
            itinerary = Itinerary(trip_id=trip.trip_id)
            self.db.add(itinerary)
            self.db.flush()

        item = ItineraryItem(
            itinerary_id=itinerary.itinerary_id,
            trip_id=trip.trip_id,
            item_type=data.item_type,
            title=data.title,
            location=data.location,
            start_time=data.start_time,
            end_time=data.end_time,
            day_number=day_number,
            estimated_cost=data.estimated_cost,
            notes=data.notes,
        )
        self.itin_repo.save_item(item)
        self.db.refresh(itinerary)
        report = self.validator.validate_trip(trip, persist=True)
        if not report.is_valid:
            self.db.rollback()
            self.db.add(
                ChangeRequestLog(
                    trip_id=trip_id,
                    change_type="ADD_ITEM",
                    success=False,
                    message="; ".join(report.conflicts),
                )
            )
            self.db.commit()
            raise ValidationConflictError("Schedule conflict detected", conflicts=report.conflicts)

        self.db.add(ChangeRequestLog(trip_id=trip_id, change_type="ADD_ITEM", success=True, message="Added item"))
        self.db.commit()
        self.db.refresh(item)
        return item, report

    def update_item(self, trip_id: int, item_id: int, user: Traveller, data: ItineraryItemUpdate) -> tuple[ItineraryItem, ValidationReport]:
        trip = self._get_authorized_trip(trip_id, user)
        item = self.itin_repo.get_item(item_id)
        if not item or item.trip_id != trip.trip_id:
            raise NotFoundError("ItineraryItem", item_id)

        if data.title is not None:
            item.title = data.title
        if data.location is not None:
            item.location = data.location
        if data.start_time is not None:
            item.start_time = data.start_time
        if data.end_time is not None:
            item.end_time = data.end_time
        if data.estimated_cost is not None:
            item.estimated_cost = data.estimated_cost
        if data.notes is not None:
            item.notes = data.notes

        if item.end_time <= item.start_time:
            raise DomainError("end_time must be after start_time", status_code=400)
        item.day_number = max(1, (item.start_time.date() - trip.start_date).days + 1)

        report = self.validator.validate_trip(trip, persist=True)
        if not report.is_valid:
            self.db.rollback()
            self.db.add(
                ChangeRequestLog(
                    trip_id=trip_id,
                    change_type="UPDATE_ITEM",
                    success=False,
                    message="; ".join(report.conflicts),
                )
            )
            self.db.commit()
            raise ValidationConflictError("Schedule conflict detected", conflicts=report.conflicts)

        self.db.add(ChangeRequestLog(trip_id=trip_id, change_type="UPDATE_ITEM", success=True, message="Updated item"))
        self.db.commit()
        return item, report

    def delete_item(self, trip_id: int, item_id: int, user: Traveller) -> ValidationReport:
        trip = self._get_authorized_trip(trip_id, user)
        item = self.itin_repo.get_item(item_id)
        if not item or item.trip_id != trip.trip_id:
            raise NotFoundError("ItineraryItem", item_id)
        self.itin_repo.delete_item(item)
        self.db.refresh(trip.itinerary)
        report = self.validator.validate_trip(trip, persist=True)
        self.db.add(ChangeRequestLog(trip_id=trip_id, change_type="DELETE_ITEM", success=True, message="Deleted item"))
        self.db.commit()
        return report
