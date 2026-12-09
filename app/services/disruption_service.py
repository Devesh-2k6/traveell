"""DisruptionMonitor (Subject in Observer Pattern) & Impact Analysis."""

import logging
from datetime import timedelta
from sqlalchemy.orm import Session

from app.models.domain import Booking, Disruption, utcnow
from app.models.exceptions import DomainError, NotFoundError
from app.models.state_machines import BookingStatus
from app.repositories.repos import BookingRepository, DisruptionRepository, TripRepository
from app.services.notification_service import (
    DisruptionObserver,
    ItineraryCheckerObserver,
    NotificationService,
)

logger = logging.getLogger(__name__)


class DisruptionMonitor:
    """Detects/injects disruptions, analyzes downstream impact, and notifies observers."""

    def __init__(self, db: Session, observers: list[DisruptionObserver] | None = None):
        self.db = db
        self.disruption_repo = DisruptionRepository(db)
        self.booking_repo = BookingRepository(db)
        self.trip_repo = TripRepository(db)
        self._observers: list[DisruptionObserver] = (
            observers
            if observers is not None
            else [NotificationService(db), ItineraryCheckerObserver(db)]
        )

    def attach(self, observer: DisruptionObserver) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def _notify_all(self, disruption: Disruption, affected_booking_ids: list[int]) -> None:
        for observer in self._observers:
            observer.update(disruption, affected_booking_ids)

    def analyze_impact(self, primary_booking: Booking, disruption_type: str, delay_minutes: int) -> list[Booking]:
        """Find all bookings in the same trip impacted by this disruption."""
        affected: list[Booking] = [primary_booking]
        trip = self.trip_repo.get_by_id(primary_booking.trip_id)
        if not trip:
            return affected

        new_end = primary_booking.end_time + timedelta(minutes=delay_minutes)
        for other in trip.bookings:
            if other.booking_id == primary_booking.booking_id:
                continue
            if other.booking_status != BookingStatus.CONFIRMED.value:
                continue
            # If primary flight/booking is cancelled or delayed past downstream start_time/check-in
            if disruption_type == "FLIGHT_CANCELLED" and other.start_time >= primary_booking.start_time:
                affected.append(other)
            elif delay_minutes > 0 and other.start_time >= primary_booking.start_time and other.start_time <= new_end + timedelta(hours=2):
                affected.append(other)
        return affected

    def record_disruption(
        self,
        trip_id: int,
        booking_id: int,
        disruption_type: str,
        delay_minutes: int = 0,
        description: str | None = None,
        source: str = "MANUAL_ADMIN",
    ) -> Disruption:
        booking = self.booking_repo.get_by_id(booking_id)
        if not booking or booking.trip_id != trip_id:
            raise NotFoundError("Booking", booking_id)
        if booking.booking_status not in {BookingStatus.CONFIRMED.value, BookingStatus.DISRUPTED.value}:
            raise DomainError(
                f"Cannot disrupt booking in status '{booking.booking_status}'",
                status_code=409,
            )

        severity = "CRITICAL" if disruption_type == "FLIGHT_CANCELLED" or delay_minutes >= 180 else (
            "HIGH" if delay_minutes >= 90 else "MEDIUM"
        )
        desc = description or f"{disruption_type} detected for {booking.title} ({delay_minutes} min delay)"

        disruption = Disruption(
            trip_id=trip_id,
            booking_id=booking_id,
            disruption_type=disruption_type,
            delay_minutes=delay_minutes,
            severity=severity,
            description=desc,
            source=source,
            is_resolved=False,
            detected_at=utcnow(),
        )
        self.disruption_repo.save(disruption)

        affected_bookings = self.analyze_impact(booking, disruption_type, delay_minutes)
        affected_ids: list[int] = []
        for b in affected_bookings:
            if b.booking_status == BookingStatus.CONFIRMED.value:
                b.transition_to(
                    BookingStatus.DISRUPTED.value,
                    f"Impacted by {disruption_type} (Disruption #{disruption.disruption_id})",
                )
            affected_ids.append(b.booking_id)

        self._notify_all(disruption, affected_ids)
        self.db.commit()
        self.db.refresh(disruption)
        logger.info("Recorded disruption #%s affecting bookings %s", disruption.disruption_id, affected_ids)
        return disruption
