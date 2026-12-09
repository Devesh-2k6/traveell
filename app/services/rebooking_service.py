"""RebookingService orchestrating alternative search, strategy ranking, and recovery."""

import json
import uuid
from datetime import datetime
from sqlalchemy.orm import Session

from app.adapters import ProviderRegistry
from app.models.domain import (
    ActivityBooking,
    Booking,
    ChangeRequestLog,
    FlightBooking,
    HotelBooking,
    Payment,
    RebookingRequest,
    Traveller,
    utcnow,
)
from app.models.exceptions import AuthorizationError, DomainError, NotFoundError
from app.models.state_machines import BookingStatus, RebookingStatus
from app.repositories.repos import (
    BookingRepository,
    DisruptionRepository,
    RebookingRepository,
    TripRepository,
)
from app.services.validator import ItineraryValidator
from app.strategies import get_rebooking_strategy


class RebookingService:
    """Manages the RebookingRequest workflow: REQUESTED -> OPTIONS_OFFERED -> ACCEPTED -> CONFIRMED."""

    def __init__(self, db: Session):
        self.db = db
        self.disruption_repo = DisruptionRepository(db)
        self.booking_repo = BookingRepository(db)
        self.rebooking_repo = RebookingRepository(db)
        self.trip_repo = TripRepository(db)
        self.validator = ItineraryValidator(db)

    def generate_options(
        self,
        disruption_id: int,
        user: Traveller,
        strategy_name: str = "CHEAPEST",
    ) -> RebookingRequest:
        disruption = self.disruption_repo.get_by_id(disruption_id)
        if not disruption:
            raise NotFoundError("Disruption", disruption_id)
        booking = self.booking_repo.get_by_id(disruption.booking_id)
        if not booking:
            raise NotFoundError("Booking", disruption.booking_id)
        if booking.traveller_id != user.traveller_id and user.role != "ADMIN":
            raise AuthorizationError("Not authorized to rebook this disruption")

        adapter = ProviderRegistry.get_adapter(booking.booking_type)
        raw_options = adapter.search_alternatives(
            booking_type=booking.booking_type,
            location=booking.location,
            original_start=booking.start_time,
            original_end=booking.end_time,
            original_amount=float(booking.amount),
            delay_minutes=disruption.delay_minutes,
        )
        strategy = get_rebooking_strategy(strategy_name)
        ranked = strategy.rank(raw_options)
        options_dicts = [opt.to_dict() for opt in ranked]

        req = RebookingRequest(
            disruption_id=disruption.disruption_id,
            booking_id=booking.booking_id,
            traveller_id=booking.traveller_id,
            strategy_used=strategy.name,
            rebooking_status=RebookingStatus.REQUESTED.value,
            steps_taken=1,
        )
        self.rebooking_repo.save(req)
        req.offered_options_json = json.dumps(options_dicts)
        req.steps_taken += 1
        req.transition_to(RebookingStatus.OPTIONS_OFFERED.value)

        self.db.commit()
        self.db.refresh(req)
        return req

    def accept_option(
        self,
        rebooking_id: int,
        option_id: str,
        user: Traveller,
    ) -> tuple[RebookingRequest, Booking]:
        req = self.rebooking_repo.get_by_id(rebooking_id)
        if not req:
            raise NotFoundError("RebookingRequest", rebooking_id)
        if req.traveller_id != user.traveller_id and user.role != "ADMIN":
            raise AuthorizationError("Not authorized to accept this rebooking")

        options = json.loads(req.offered_options_json or "[]")
        selected = next((o for o in options if o["option_id"] == option_id), None)
        if not selected:
            raise DomainError(f"Option '{option_id}' not found in offered options", status_code=400)

        req.selected_option_json = json.dumps(selected)
        req.steps_taken += 1
        req.transition_to(RebookingStatus.ACCEPTED.value)

        old_booking = self.booking_repo.get_by_id(req.booking_id)
        if not old_booking:
            raise NotFoundError("Booking", req.booking_id)

        adapter = ProviderRegistry.get_adapter(old_booking.booking_type)
        provider_res = adapter.book({**selected, "amount": selected["price"]})
        if not provider_res.success:
            req.transition_to(RebookingStatus.FAILED.value)
            self.db.commit()
            raise DomainError("Provider failed to confirm replacement booking", status_code=502)

        new_start = datetime.fromisoformat(selected["start_time"])
        new_end = datetime.fromisoformat(selected["end_time"])

        common = dict(
            trip_id=old_booking.trip_id,
            traveller_id=old_booking.traveller_id,
            policy_id=old_booking.policy_id,
            provider_name=provider_res.provider_name,
            provider_reference=provider_res.provider_reference,
            provider_confirmed_snapshot=json.dumps(provider_res.confirmed_snapshot),
            title=selected["title"],
            location=old_booking.location,
            start_time=new_start,
            end_time=new_end,
            amount=selected["price"],
            currency=old_booking.currency,
            booking_status=BookingStatus.DRAFT.value,
            cancellation_deadline=old_booking.cancellation_deadline,
        )

        new_booking: Booking
        if old_booking.booking_type == "FLIGHT":
            new_booking = FlightBooking(
                **common,
                flight_number=selected.get("details", {}).get("flight_number", old_booking.flight_number),
                origin_airport=old_booking.origin_airport,
                destination_airport=old_booking.destination_airport,
                seat_class=old_booking.seat_class,
            )
        elif old_booking.booking_type == "HOTEL":
            new_booking = HotelBooking(
                **common,
                hotel_name=selected.get("details", {}).get("hotel_name", selected["title"]),
                room_type=selected.get("details", {}).get("room_type", old_booking.room_type),
                check_in_date=new_start.date(),
                check_out_date=new_end.date(),
            )
        else:
            new_booking = ActivityBooking(
                **common,
                activity_name=selected["title"],
                venue=old_booking.venue,
                participants=old_booking.participants,
            )

        self.booking_repo.save(new_booking)
        new_booking.transition_to(BookingStatus.PENDING.value, "Rebooking submitted to provider")
        new_booking.transition_to(BookingStatus.CONFIRMED.value, f"Replacement for Booking #{old_booking.booking_id}")

        self.db.add(
            Payment(
                booking_id=new_booking.booking_id,
                amount=new_booking.amount,
                refund_amount=0.0,
                payment_method="REBOOKING_EXCHANGE",
                payment_status="PAID",
                transaction_ref=f"RBK-{uuid.uuid4().hex[:10].upper()}",
            )
        )

        # Transition old booking to REBOOKED and any other disrupted bookings on this disruption if resolved
        old_booking.replaced_by_booking_id = new_booking.booking_id
        if old_booking.booking_status == BookingStatus.DISRUPTED.value:
            old_booking.transition_to(BookingStatus.REBOOKED.value, f"Replaced by Booking #{new_booking.booking_id}")

        req.new_booking_id = new_booking.booking_id
        req.steps_taken += 1
        req.transition_to(RebookingStatus.CONFIRMED.value)

        disruption = self.disruption_repo.get_by_id(req.disruption_id)
        if disruption:
            disruption.is_resolved = True
            disruption.resolved_at = utcnow()

        trip = self.trip_repo.get_by_id(old_booking.trip_id)
        if trip:
            # Also restore any downstream bookings on the same trip that were marked DISRUPTED by this event
            for b in trip.bookings:
                if b.booking_id != old_booking.booking_id and b.booking_status == BookingStatus.DISRUPTED.value:
                    b.transition_to(BookingStatus.CANCELLED.value, "Superseded during trip recovery")
            self.validator.validate_trip(trip, persist=True)

        self.db.add(
            ChangeRequestLog(
                trip_id=old_booking.trip_id,
                booking_id=new_booking.booking_id,
                change_type="REBOOKING",
                success=True,
                message=f"Rebooked using {req.strategy_used}",
            )
        )
        self.db.commit()
        self.db.refresh(req)
        self.db.refresh(new_booking)
        return req, new_booking
