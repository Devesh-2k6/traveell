"""SQLAlchemy 2.x ORM models and OOAD domain entities."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.state_machines import (
    BookingStateMachine,
    BookingStatus,
    RebookingStateMachine,
    RebookingStatus,
    TripStateMachine,
    TripStatus,
)


def utcnow() -> datetime:
    """Return naive UTC datetime for consistent SQLite/PostgreSQL storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Traveller(Base):
    """Registered user (TRAVELLER or ADMIN) with travel preferences."""

    __tablename__ = "traveller"

    traveller_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="TRAVELLER")
    budget_min: Mapped[float] = mapped_column(Numeric(12, 2), default=500.0)
    budget_max: Mapped[float] = mapped_column(Numeric(12, 2), default=5000.0)
    travel_style: Mapped[str] = mapped_column(String(60), default="BALANCED")
    food_preferences: Mapped[str] = mapped_column(String(255), default="NONE")
    accessibility_needs: Mapped[str] = mapped_column(String(255), default="NONE")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    trips: Mapped[list["Trip"]] = relationship(back_populates="traveller", cascade="all, delete-orphan")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="traveller", cascade="all, delete-orphan")


class Destination(Base):
    """Travel destination with seasonal, budget, and interest metadata."""

    __tablename__ = "destination"

    destination_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    country: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    best_season: Mapped[str] = mapped_column(String(60), nullable=False)
    avg_daily_budget: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    interests: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    sample_hotels: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    transport_options: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Numeric(9, 6), nullable=True)

    attractions: Mapped[list["Attraction"]] = relationship(back_populates="destination", cascade="all, delete-orphan")

    __table_args__ = (Index("idx_destination_city_country", "city", "country"),)


class Attraction(Base):
    """Point of interest within a Destination."""

    __tablename__ = "attraction"

    attraction_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    destination_id: Mapped[int] = mapped_column(ForeignKey("destination.destination_id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    estimated_cost: Mapped[float] = mapped_column(Numeric(10, 2), default=0.0, nullable=False)
    duration_hours: Mapped[float] = mapped_column(Numeric(4, 2), default=2.0, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    destination: Mapped["Destination"] = relationship(back_populates="attractions")


class Trip(Base):
    """Core trip entity linking itinerary, bookings, expenses, and disruptions."""

    __tablename__ = "trip"

    trip_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    traveller_id: Mapped[int] = mapped_column(ForeignKey("traveller.traveller_id", ondelete="CASCADE"), nullable=False, index=True)
    destination_id: Mapped[int] = mapped_column(ForeignKey("destination.destination_id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    budget: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=TripStatus.PLANNED.value, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    traveller: Mapped["Traveller"] = relationship(back_populates="trips")
    destination: Mapped["Destination"] = relationship()
    itinerary: Mapped[Optional["Itinerary"]] = relationship(back_populates="trip", uselist=False, cascade="all, delete-orphan")
    bookings: Mapped[list["Booking"]] = relationship(back_populates="trip", cascade="all, delete-orphan")
    expenses: Mapped[list["Expense"]] = relationship(back_populates="trip", cascade="all, delete-orphan")
    disruptions: Mapped[list["Disruption"]] = relationship(back_populates="trip", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="ck_trip_dates"),
        Index("idx_trip_dates", "start_date", "end_date"),
    )

    @property
    def travel_duration(self) -> int:
        """Computed trip duration in days (inclusive)."""
        return (self.end_date - self.start_date).days + 1

    def transition_to(self, target_status: str) -> str:
        """Enforce TripStateMachine before updating status."""
        self.status = TripStateMachine.transition(self.status, target_status)
        self.updated_at = utcnow()
        return self.status


class Itinerary(Base):
    """Day-by-day schedule container for a Trip."""

    __tablename__ = "itinerary"

    itinerary_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trip.trip_id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    completeness_pct: Mapped[float] = mapped_column(Numeric(5, 2), default=0.0, nullable=False)
    is_consistent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_validated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    trip: Mapped["Trip"] = relationship(back_populates="itinerary")
    items: Mapped[list["ItineraryItem"]] = relationship(
        back_populates="itinerary",
        cascade="all, delete-orphan",
        order_by="ItineraryItem.start_time",
    )


class ItineraryItem(Base):
    """Individual scheduled event (FLIGHT, HOTEL, ACTIVITY, TRANSFER) in an Itinerary."""

    __tablename__ = "itinerary_item"

    item_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    itinerary_id: Mapped[int] = mapped_column(ForeignKey("itinerary.itinerary_id", ondelete="CASCADE"), nullable=False, index=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trip.trip_id", ondelete="CASCADE"), nullable=False)
    item_type: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str] = mapped_column(String(150), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_cost: Mapped[float] = mapped_column(Numeric(10, 2), default=0.0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    itinerary: Mapped["Itinerary"] = relationship(back_populates="items")

    __table_args__ = (
        CheckConstraint("end_time > start_time", name="ck_item_times"),
        Index("idx_item_trip_time", "trip_id", "start_time", "end_time"),
    )


class CancellationPolicy(Base):
    """Policy governing refund percentages around a booking's cancellation deadline."""

    __tablename__ = "cancellation_policy"

    policy_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    booking_type: Mapped[str] = mapped_column(String(20), nullable=False)
    full_refund_hours_before: Mapped[int] = mapped_column(Integer, default=48, nullable=False)
    partial_refund_pct: Mapped[float] = mapped_column(Numeric(5, 2), default=50.0, nullable=False)
    partial_window_hours: Mapped[int] = mapped_column(Integer, default=48, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    def calculate_refund(
        self,
        amount: float,
        cancellation_deadline: datetime,
        at_time: Optional[datetime] = None,
    ) -> tuple[float, float, str]:
        """Compute (refund_amount, refund_pct, tier_description).

        Rules:
        - At or before cancellation_deadline: 100% refund
        - Within partial_window_hours (default 48h) after deadline: partial_refund_pct (default 50%)
        - After partial window: 0% refund
        """
        now = at_time or utcnow()
        amt = float(amount)
        if now <= cancellation_deadline:
            return round(amt, 2), 100.0, "Full refund (cancelled before deadline)"
        partial_cutoff = cancellation_deadline + timedelta(hours=int(self.partial_window_hours))
        if now <= partial_cutoff:
            pct = float(self.partial_refund_pct)
            return round(amt * (pct / 100.0), 2), pct, f"Partial refund ({pct:.0f}% within {self.partial_window_hours}h grace window)"
        return 0.0, 0.0, "No refund (past cancellation grace window)"


class Booking(Base):
    """Polymorphic abstract Booking base class (Single Table Inheritance).

    Encapsulates state transitions via BookingStateMachine and logs every
    transition in BookingStatusHistory.
    """

    __tablename__ = "booking"

    booking_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trip.trip_id", ondelete="CASCADE"), nullable=False, index=True)
    traveller_id: Mapped[int] = mapped_column(ForeignKey("traveller.traveller_id", ondelete="CASCADE"), nullable=False, index=True)
    policy_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cancellation_policy.policy_id"), nullable=True)
    booking_type: Mapped[str] = mapped_column(String(20), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    provider_reference: Mapped[str] = mapped_column(String(100), nullable=False)
    provider_confirmed_snapshot: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str] = mapped_column(String(150), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    booking_status: Mapped[str] = mapped_column(String(20), default=BookingStatus.DRAFT.value, nullable=False, index=True)
    cancellation_deadline: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    replaced_by_booking_id: Mapped[Optional[int]] = mapped_column(ForeignKey("booking.booking_id"), nullable=True)

    # Type-specific columns
    flight_number: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    origin_airport: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    destination_airport: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    seat_class: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    hotel_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    room_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    check_in_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    check_out_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    activity_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    venue: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    participants: Mapped[Optional[int]] = mapped_column(Integer, default=1, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    trip: Mapped["Trip"] = relationship(back_populates="bookings")
    policy: Mapped[Optional["CancellationPolicy"]] = relationship()
    status_history: Mapped[list["BookingStatusHistory"]] = relationship(
        back_populates="booking",
        cascade="all, delete-orphan",
        order_by="BookingStatusHistory.changed_at",
    )
    payments: Mapped[list["Payment"]] = relationship(back_populates="booking", cascade="all, delete-orphan")

    __mapper_args__ = {
        "polymorphic_identity": "BOOKING",
        "polymorphic_on": "booking_type",
    }

    __table_args__ = (
        CheckConstraint("end_time >= start_time", name="ck_booking_times"),
        Index("idx_booking_dates", "start_time", "end_time"),
    )

    def transition_to(self, target_status: str, reason: str = "") -> BookingStatusHistory:
        """Encapsulated state transition with automatic audit history logging."""
        old_status = self.booking_status
        new_status = BookingStateMachine.transition(old_status, target_status)
        self.booking_status = new_status
        self.updated_at = utcnow()
        history = BookingStatusHistory(
            booking_id=self.booking_id,
            from_status=old_status,
            to_status=new_status,
            reason=reason or f"Transition {old_status} -> {new_status}",
            changed_at=utcnow(),
        )
        self.status_history.append(history)
        return history

    def validate_details(self) -> list[str]:
        """Polymorphic validation hook overridden by subclasses."""
        errors: list[str] = []
        if self.end_time < self.start_time:
            errors.append("Booking end_time must be >= start_time")
        if float(self.amount) < 0:
            errors.append("Booking amount cannot be negative")
        return errors

    def compute_refund(self, at_time: Optional[datetime] = None) -> tuple[float, float, str]:
        """Compute refund using attached CancellationPolicy or default 100/50/0 rule."""
        if self.policy is not None:
            return self.policy.calculate_refund(float(self.amount), self.cancellation_deadline, at_time)
        default_policy = CancellationPolicy(
            name="Standard",
            booking_type=self.booking_type,
            full_refund_hours_before=48,
            partial_refund_pct=50.0,
            partial_window_hours=48,
        )
        return default_policy.calculate_refund(float(self.amount), self.cancellation_deadline, at_time)


class FlightBooking(Booking):
    """Flight reservation subclass."""

    __mapper_args__ = {"polymorphic_identity": "FLIGHT"}

    def validate_details(self) -> list[str]:
        errors = super().validate_details()
        if not self.flight_number:
            errors.append("FlightBooking requires flight_number")
        if not self.origin_airport or not self.destination_airport:
            errors.append("FlightBooking requires origin_airport and destination_airport")
        return errors


class HotelBooking(Booking):
    """Hotel reservation subclass."""

    __mapper_args__ = {"polymorphic_identity": "HOTEL"}

    def validate_details(self) -> list[str]:
        errors = super().validate_details()
        if not self.hotel_name:
            errors.append("HotelBooking requires hotel_name")
        if self.check_in_date and self.check_out_date and self.check_out_date <= self.check_in_date:
            errors.append("HotelBooking check_out_date must be after check_in_date")
        return errors


class ActivityBooking(Booking):
    """Activity/tour reservation subclass."""

    __mapper_args__ = {"polymorphic_identity": "ACTIVITY"}

    def validate_details(self) -> list[str]:
        errors = super().validate_details()
        if not self.activity_name:
            errors.append("ActivityBooking requires activity_name")
        if self.participants is not None and self.participants < 1:
            errors.append("ActivityBooking participants must be >= 1")
        return errors


class BookingStatusHistory(Base):
    """Immutable audit log of every Booking state transition."""

    __tablename__ = "booking_status_history"

    history_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("booking.booking_id", ondelete="CASCADE"), nullable=False, index=True)
    from_status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    booking: Mapped["Booking"] = relationship(back_populates="status_history")


class Payment(Base):
    """Simulated payment and refund transaction record."""

    __tablename__ = "payment"

    payment_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("booking.booking_id", ondelete="CASCADE"), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    refund_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(50), default="CARD_SIMULATED", nullable=False)
    payment_status: Mapped[str] = mapped_column(String(30), default="PAID", nullable=False)
    transaction_ref: Mapped[str] = mapped_column(String(100), nullable=False)
    paid_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    booking: Mapped["Booking"] = relationship(back_populates="payments")


class Disruption(Base):
    """Real-time or injected disruption event affecting a Booking and Trip."""

    __tablename__ = "disruption"

    disruption_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trip.trip_id", ondelete="CASCADE"), nullable=False, index=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("booking.booking_id", ondelete="CASCADE"), nullable=False, index=True)
    disruption_type: Mapped[str] = mapped_column(String(30), nullable=False)
    delay_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="MEDIUM", nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="POLL_FEED", nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    trip: Mapped["Trip"] = relationship(back_populates="disruptions")
    booking: Mapped["Booking"] = relationship()


class Notification(Base):
    """Multi-channel notification emitted by NotificationService observer."""

    __tablename__ = "notification"

    notification_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    traveller_id: Mapped[int] = mapped_column(ForeignKey("traveller.traveller_id", ondelete="CASCADE"), nullable=False, index=True)
    disruption_id: Mapped[Optional[int]] = mapped_column(ForeignKey("disruption.disruption_id", ondelete="SET NULL"), nullable=True)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(20), default="SENT", nullable=False, index=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    traveller: Mapped["Traveller"] = relationship(back_populates="notifications")


class RebookingRequest(Base):
    """Tracks the disruption recovery rebooking workflow using RebookingStateMachine."""

    __tablename__ = "rebooking_request"

    rebooking_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    disruption_id: Mapped[int] = mapped_column(ForeignKey("disruption.disruption_id", ondelete="CASCADE"), nullable=False, index=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("booking.booking_id", ondelete="CASCADE"), nullable=False)
    traveller_id: Mapped[int] = mapped_column(ForeignKey("traveller.traveller_id", ondelete="CASCADE"), nullable=False)
    strategy_used: Mapped[str] = mapped_column(String(40), default="CHEAPEST", nullable=False)
    rebooking_status: Mapped[str] = mapped_column(String(20), default=RebookingStatus.REQUESTED.value, nullable=False, index=True)
    offered_options_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    selected_option_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    new_booking_id: Mapped[Optional[int]] = mapped_column(ForeignKey("booking.booking_id"), nullable=True)
    steps_taken: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    def transition_to(self, target_status: str) -> str:
        self.rebooking_status = RebookingStateMachine.transition(self.rebooking_status, target_status)
        if target_status == RebookingStatus.CONFIRMED.value:
            self.resolved_at = utcnow()
        return self.rebooking_status


class Expense(Base):
    """Trip expense entry for planned vs actual budget variance tracking."""

    __tablename__ = "expense"

    expense_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trip.trip_id", ondelete="CASCADE"), nullable=False, index=True)
    traveller_id: Mapped[int] = mapped_column(ForeignKey("traveller.traveller_id", ondelete="CASCADE"), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    planned_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    actual_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0.0, nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    trip: Mapped["Trip"] = relationship(back_populates="expenses")


class ChangeRequestLog(Base):
    """Logs schedule/itinerary/booking change requests for success-rate metrics."""

    __tablename__ = "change_request_log"

    change_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trip.trip_id", ondelete="CASCADE"), nullable=False, index=True)
    booking_id: Mapped[Optional[int]] = mapped_column(ForeignKey("booking.booking_id", ondelete="SET NULL"), nullable=True)
    change_type: Mapped[str] = mapped_column(String(50), nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    message: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class HealthCheckLog(Base):
    """Heartbeat log written by APScheduler to compute application_uptime."""

    __tablename__ = "health_check_log"

    check_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    response_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    checked_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)
