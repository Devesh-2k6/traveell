"""BookingService handling polymorphic booking creation, payment simulation, and accommodation changes."""

import json
import uuid
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.adapters import ProviderRegistry
from app.models.domain import (
    ActivityBooking,
    Booking,
    ChangeRequestLog,
    FlightBooking,
    HotelBooking,
    Payment,
    Traveller,
)
from app.models.exceptions import AuthorizationError, DomainError, NotFoundError, ValidationConflictError
from app.models.state_machines import BookingStatus
from app.repositories.repos import BookingRepository, TripRepository
from app.schemas.schemas import AccommodationChangeRequest, BookingCreate
from app.services.validator import ItineraryValidator


class BookingService:
    """Creates, validates, confirms, and modifies polymorphic Bookings."""

    def __init__(self, db: Session):
        self.db = db
        self.booking_repo = BookingRepository(db)
        self.trip_repo = TripRepository(db)
        self.validator = ItineraryValidator(db)

    def create_and_confirm_booking(self, user: Traveller, data: BookingCreate) -> Booking:
        trip = self.trip_repo.get_by_id(data.trip_id)
        if not trip:
            raise NotFoundError("Trip", data.trip_id)
        if trip.traveller_id != user.traveller_id and user.role != "ADMIN":
            raise AuthorizationError("You cannot book on another user's trip")
        if data.end_time < data.start_time:
            raise DomainError("Booking end_time must be >= start_time", status_code=400)
        if data.start_time.date() < trip.start_date or data.end_time.date() > trip.end_date:
            raise ValidationConflictError(
                "Booking dates must fall within trip dates",
                conflicts=[f"{data.start_time.date()}..{data.end_time.date()} outside {trip.start_date}..{trip.end_date}"],
            )

        policy = self.booking_repo.get_default_policy(data.booking_type)
        hours_before = policy.full_refund_hours_before if policy else 48
        deadline = data.start_time - timedelta(hours=hours_before)

        adapter = ProviderRegistry.get_adapter(data.booking_type)
        common_kwargs = dict(
            trip_id=trip.trip_id,
            traveller_id=user.traveller_id,
            policy_id=policy.policy_id if policy else None,
            provider_name=adapter.provider_name,
            provider_reference="PENDING",
            title=data.title,
            location=data.location,
            start_time=data.start_time,
            end_time=data.end_time,
            amount=data.amount,
            booking_status=BookingStatus.DRAFT.value,
            cancellation_deadline=deadline,
        )

        booking: Booking
        if data.booking_type == "FLIGHT":
            booking = FlightBooking(
                **common_kwargs,
                flight_number=data.flight_number or f"FL{uuid.uuid4().hex[:4].upper()}",
                origin_airport=data.origin_airport or "JFK",
                destination_airport=data.destination_airport or "CDG",
                seat_class=data.seat_class or "ECONOMY",
            )
        elif data.booking_type == "HOTEL":
            booking = HotelBooking(
                **common_kwargs,
                hotel_name=data.hotel_name or data.title,
                room_type=data.room_type or "STANDARD",
                check_in_date=data.check_in_date or data.start_time.date(),
                check_out_date=data.check_out_date or data.end_time.date(),
            )
        else:
            booking = ActivityBooking(
                **common_kwargs,
                activity_name=data.activity_name or data.title,
                venue=data.venue or data.location,
                participants=data.participants or 1,
            )

        detail_errors = booking.validate_details()
        if detail_errors:
            raise DomainError("; ".join(detail_errors), status_code=400)

        self.booking_repo.save(booking)
        booking.transition_to(BookingStatus.PENDING.value, "Submitted to provider")

        # Call external provider adapter & simulate payment
        provider_res = adapter.book(
            {
                "title": booking.title,
                "start_time": booking.start_time,
                "end_time": booking.end_time,
                "amount": float(booking.amount),
            }
        )
        if not provider_res.success:
            booking.transition_to(BookingStatus.FAILED.value, provider_res.message)
            self.db.commit()
            raise DomainError("Provider booking failed", status_code=502)

        booking.provider_reference = provider_res.provider_reference
        booking.provider_confirmed_snapshot = json.dumps(provider_res.confirmed_snapshot)
        booking.transition_to(BookingStatus.CONFIRMED.value, "Provider confirmed & payment captured")

        payment = Payment(
            booking_id=booking.booking_id,
            amount=booking.amount,
            refund_amount=0.0,
            payment_method="CARD_SIMULATED",
            payment_status="PAID",
            transaction_ref=f"TXN-{uuid.uuid4().hex[:10].upper()}",
        )
        self.db.add(payment)
        self.db.flush()

        self.validator.validate_trip(trip, persist=True)
        self.db.commit()
        self.db.refresh(booking)
        return booking

    def change_accommodation(
        self,
        booking_id: int,
        user: Traveller,
        req: AccommodationChangeRequest,
    ) -> Booking:
        booking = self.booking_repo.get_by_id(booking_id)
        if not booking:
            raise NotFoundError("Booking", booking_id)
        if booking.traveller_id != user.traveller_id and user.role != "ADMIN":
            raise AuthorizationError("Not authorized to modify this booking")
        if booking.booking_type != "HOTEL":
            raise DomainError("Accommodation change is only valid for HOTEL bookings", status_code=400)
        if req.new_check_out <= req.new_check_in:
            raise DomainError("new_check_out must be after new_check_in", status_code=400)

        trip = self.trip_repo.get_by_id(booking.trip_id)
        assert trip is not None
        if req.new_check_in < trip.start_date or req.new_check_out > trip.end_date:
            raise ValidationConflictError("New hotel dates must fall within trip dates")

        if booking.booking_status == BookingStatus.CONFIRMED.value:
            booking.transition_to(BookingStatus.MODIFIED.value, "Accommodation date/hotel change requested")

        booking.check_in_date = req.new_check_in
        booking.check_out_date = req.new_check_out
        booking.start_time = datetime.combine(req.new_check_in, booking.start_time.time())
        booking.end_time = datetime.combine(req.new_check_out, booking.end_time.time())
        if req.new_hotel_name:
            booking.hotel_name = req.new_hotel_name
            booking.title = f"{req.new_hotel_name} ({req.new_room_type or booking.room_type or 'STANDARD'})"
        if req.new_room_type:
            booking.room_type = req.new_room_type

        booking.provider_confirmed_snapshot = json.dumps(
            {
                "title": booking.title,
                "start_time": str(booking.start_time),
                "end_time": str(booking.end_time),
                "amount": float(booking.amount),
            }
        )
        if booking.booking_status == BookingStatus.MODIFIED.value:
            booking.transition_to(BookingStatus.CONFIRMED.value, "Accommodation change confirmed")

        self.validator.validate_trip(trip, persist=True)
        self.db.add(
            ChangeRequestLog(
                trip_id=trip.trip_id,
                booking_id=booking.booking_id,
                change_type="ACCOMMODATION_CHANGE",
                success=True,
                message="Hotel dates updated",
            )
        )
        self.db.commit()
        self.db.refresh(booking)
        return booking
