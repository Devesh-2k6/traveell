"""CancellationService enforcing CancellationPolicy and refund calculations."""

from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session

from app.adapters import ProviderRegistry
from app.models.domain import Booking, ChangeRequestLog, Traveller, Trip
from app.models.exceptions import AuthorizationError, NotFoundError
from app.models.state_machines import BookingStatus, TripStatus
from app.repositories.repos import BookingRepository, TripRepository


class CancellationService:
    """Handles refund previews, single booking cancellations, and whole-trip cancellations."""

    def __init__(self, db: Session):
        self.db = db
        self.booking_repo = BookingRepository(db)
        self.trip_repo = TripRepository(db)

    def preview_refund(
        self,
        booking_id: int,
        user: Traveller,
        at_time: Optional[datetime] = None,
    ) -> dict:
        booking = self.booking_repo.get_by_id(booking_id)
        if not booking:
            raise NotFoundError("Booking", booking_id)
        if booking.traveller_id != user.traveller_id and user.role != "ADMIN":
            raise AuthorizationError("Not authorized to view this booking")

        refund_amt, refund_pct, explanation = booking.compute_refund(at_time)
        return {
            "booking_id": booking.booking_id,
            "booking_status": booking.booking_status,
            "original_amount": float(booking.amount),
            "refund_amount": refund_amt,
            "refund_pct": refund_pct,
            "cancellation_deadline": booking.cancellation_deadline,
            "policy_explanation": explanation,
        }

    def cancel_booking(
        self,
        booking_id: int,
        user: Traveller,
        reason: str = "Cancelled by traveller",
        at_time: Optional[datetime] = None,
    ) -> tuple[Booking, float]:
        booking = self.booking_repo.get_by_id(booking_id)
        if not booking:
            raise NotFoundError("Booking", booking_id)
        if booking.traveller_id != user.traveller_id and user.role != "ADMIN":
            raise AuthorizationError("Not authorized to cancel this booking")

        refund_amt, refund_pct, _ = booking.compute_refund(at_time)
        booking.transition_to(BookingStatus.CANCELLED.value, reason)

        adapter = ProviderRegistry.get_adapter(booking.booking_type)
        adapter.cancel(booking.provider_reference)

        for payment in booking.payments:
            if payment.payment_status == "PAID":
                payment.refund_amount = refund_amt
                payment.payment_status = (
                    "REFUNDED" if refund_pct >= 100.0 else ("PARTIALLY_REFUNDED" if refund_amt > 0 else "PAID")
                )

        self.db.add(
            ChangeRequestLog(
                trip_id=booking.trip_id,
                booking_id=booking.booking_id,
                change_type="CANCEL_BOOKING",
                success=True,
                message=f"Refunded {refund_amt:.2f}",
            )
        )
        self.db.commit()
        self.db.refresh(booking)
        return booking, refund_amt

    def cancel_trip(self, trip_id: int, user: Traveller, reason: str = "Trip cancelled") -> tuple[Trip, float]:
        trip = self.trip_repo.get_by_id(trip_id)
        if not trip:
            raise NotFoundError("Trip", trip_id)
        if trip.traveller_id != user.traveller_id and user.role != "ADMIN":
            raise AuthorizationError("Not authorized to cancel this trip")

        total_refund = 0.0
        for booking in trip.bookings:
            if booking.booking_status in {BookingStatus.CONFIRMED.value, BookingStatus.DISRUPTED.value}:
                refund_amt, refund_pct, _ = booking.compute_refund()
                booking.transition_to(BookingStatus.CANCELLED.value, reason)
                adapter = ProviderRegistry.get_adapter(booking.booking_type)
                adapter.cancel(booking.provider_reference)
                for payment in booking.payments:
                    if payment.payment_status == "PAID":
                        payment.refund_amount = refund_amt
                        payment.payment_status = (
                            "REFUNDED" if refund_pct >= 100.0 else ("PARTIALLY_REFUNDED" if refund_amt > 0 else "PAID")
                        )
                total_refund += refund_amt

        trip.transition_to(TripStatus.CANCELLED.value)
        self.db.add(
            ChangeRequestLog(
                trip_id=trip.trip_id,
                change_type="CANCEL_TRIP",
                success=True,
                message=f"Total refund {total_refund:.2f}",
            )
        )
        self.db.commit()
        self.db.refresh(trip)
        return trip, round(total_refund, 2)
