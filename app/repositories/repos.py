"""Data-access repositories encapsulating SQLAlchemy queries."""

from typing import Optional
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.domain import (
    Booking,
    CancellationPolicy,
    Destination,
    Disruption,
    Expense,
    Itinerary,
    ItineraryItem,
    Notification,
    RebookingRequest,
    Traveller,
    Trip,
)


class TravellerRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, traveller_id: int) -> Optional[Traveller]:
        return self.db.get(Traveller, traveller_id)

    def get_by_email(self, email: str) -> Optional[Traveller]:
        return self.db.scalar(select(Traveller).where(Traveller.email == email))

    def list_all(self) -> list[Traveller]:
        return list(self.db.scalars(select(Traveller).order_by(Traveller.traveller_id)))

    def save(self, traveller: Traveller) -> Traveller:
        self.db.add(traveller)
        self.db.flush()
        return traveller


class DestinationRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, destination_id: int) -> Optional[Destination]:
        stmt = (
            select(Destination)
            .options(joinedload(Destination.attractions))
            .where(Destination.destination_id == destination_id)
        )
        return self.db.scalar(stmt)

    def search(
        self,
        q: Optional[str] = None,
        country: Optional[str] = None,
        season: Optional[str] = None,
        max_budget: Optional[float] = None,
        interest: Optional[str] = None,
    ) -> list[Destination]:
        stmt = select(Destination).options(joinedload(Destination.attractions))
        if q:
            like = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    Destination.name.ilike(like),
                    Destination.city.ilike(like),
                    Destination.country.ilike(like),
                    Destination.description.ilike(like),
                )
            )
        if country:
            stmt = stmt.where(Destination.country.ilike(f"%{country.strip()}%"))
        if season:
            stmt = stmt.where(Destination.best_season.ilike(f"%{season.strip()}%"))
        if max_budget is not None:
            stmt = stmt.where(Destination.avg_daily_budget <= max_budget)
        if interest:
            stmt = stmt.where(Destination.interests.ilike(f"%{interest.strip()}%"))
        return list(self.db.scalars(stmt.order_by(Destination.name)).unique())


class TripRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, trip_id: int) -> Optional[Trip]:
        stmt = (
            select(Trip)
            .options(
                joinedload(Trip.destination),
                joinedload(Trip.itinerary).joinedload(Itinerary.items),
                joinedload(Trip.bookings),
            )
            .where(Trip.trip_id == trip_id)
        )
        return self.db.scalar(stmt)

    def list_by_traveller(self, traveller_id: int) -> list[Trip]:
        stmt = (
            select(Trip)
            .options(joinedload(Trip.destination), joinedload(Trip.bookings))
            .where(Trip.traveller_id == traveller_id)
            .order_by(Trip.start_date.asc())
        )
        return list(self.db.scalars(stmt).unique())

    def list_all(self) -> list[Trip]:
        return list(self.db.scalars(select(Trip).order_by(Trip.trip_id)).unique())

    def save(self, trip: Trip) -> Trip:
        self.db.add(trip)
        self.db.flush()
        return trip


class ItineraryRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_trip_id(self, trip_id: int) -> Optional[Itinerary]:
        stmt = (
            select(Itinerary)
            .options(joinedload(Itinerary.items))
            .where(Itinerary.trip_id == trip_id)
        )
        return self.db.scalar(stmt)

    def get_item(self, item_id: int) -> Optional[ItineraryItem]:
        return self.db.get(ItineraryItem, item_id)

    def save_item(self, item: ItineraryItem) -> ItineraryItem:
        self.db.add(item)
        self.db.flush()
        return item

    def delete_item(self, item: ItineraryItem) -> None:
        self.db.delete(item)
        self.db.flush()


class BookingRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, booking_id: int) -> Optional[Booking]:
        stmt = (
            select(Booking)
            .options(
                joinedload(Booking.policy),
                joinedload(Booking.status_history),
                joinedload(Booking.payments),
            )
            .where(Booking.booking_id == booking_id)
        )
        return self.db.scalar(stmt)

    def list_by_trip(self, trip_id: int) -> list[Booking]:
        stmt = select(Booking).where(Booking.trip_id == trip_id).order_by(Booking.start_time.asc())
        return list(self.db.scalars(stmt))

    def list_by_traveller(self, traveller_id: int) -> list[Booking]:
        stmt = select(Booking).where(Booking.traveller_id == traveller_id).order_by(Booking.start_time.asc())
        return list(self.db.scalars(stmt))

    def list_confirmed(self) -> list[Booking]:
        stmt = select(Booking).where(Booking.booking_status == "CONFIRMED")
        return list(self.db.scalars(stmt))

    def get_default_policy(self, booking_type: str) -> Optional[CancellationPolicy]:
        return self.db.scalar(select(CancellationPolicy).where(CancellationPolicy.booking_type == booking_type))

    def save(self, booking: Booking) -> Booking:
        self.db.add(booking)
        self.db.flush()
        return booking


class DisruptionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, disruption_id: int) -> Optional[Disruption]:
        return self.db.get(Disruption, disruption_id)

    def list_by_trip(self, trip_id: int) -> list[Disruption]:
        stmt = select(Disruption).where(Disruption.trip_id == trip_id).order_by(Disruption.detected_at.desc())
        return list(self.db.scalars(stmt))

    def list_for_traveller(self, traveller_id: int) -> list[Disruption]:
        stmt = (
            select(Disruption)
            .join(Trip, Disruption.trip_id == Trip.trip_id)
            .where(Trip.traveller_id == traveller_id)
            .order_by(Disruption.detected_at.desc())
        )
        return list(self.db.scalars(stmt))

    def list_active(self) -> list[Disruption]:
        stmt = select(Disruption).where(Disruption.is_resolved.is_(False)).order_by(Disruption.detected_at.desc())
        return list(self.db.scalars(stmt))

    def save(self, disruption: Disruption) -> Disruption:
        self.db.add(disruption)
        self.db.flush()
        return disruption


class NotificationRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_by_traveller(self, traveller_id: int) -> list[Notification]:
        stmt = (
            select(Notification)
            .where(Notification.traveller_id == traveller_id)
            .order_by(Notification.created_at.desc())
        )
        return list(self.db.scalars(stmt))

    def save(self, notification: Notification) -> Notification:
        self.db.add(notification)
        self.db.flush()
        return notification


class RebookingRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, rebooking_id: int) -> Optional[RebookingRequest]:
        return self.db.get(RebookingRequest, rebooking_id)

    def get_by_disruption(self, disruption_id: int) -> Optional[RebookingRequest]:
        stmt = (
            select(RebookingRequest)
            .where(RebookingRequest.disruption_id == disruption_id)
            .order_by(RebookingRequest.requested_at.desc())
        )
        return self.db.scalar(stmt)

    def save(self, req: RebookingRequest) -> RebookingRequest:
        self.db.add(req)
        self.db.flush()
        return req


class ExpenseRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_by_trip(self, trip_id: int) -> list[Expense]:
        stmt = select(Expense).where(Expense.trip_id == trip_id).order_by(Expense.expense_date.asc())
        return list(self.db.scalars(stmt))

    def save(self, expense: Expense) -> Expense:
        self.db.add(expense)
        self.db.flush()
        return expense
