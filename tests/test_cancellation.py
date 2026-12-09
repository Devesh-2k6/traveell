"""Unit tests for CancellationPolicy refund calculation before and after deadline."""

from datetime import datetime, timedelta

from app.models.domain import FlightBooking
from app.models.state_machines import BookingStatus


def test_refund_tiers(db_session, sample_context):
    trip = sample_context["trip"]
    user = sample_context["user"]
    policy = sample_context["p_flight"]
    deadline = datetime(2027, 5, 8, 8, 0)

    booking = FlightBooking(
        trip_id=trip.trip_id,
        traveller_id=user.traveller_id,
        policy_id=policy.policy_id,
        provider_name="SkyLink GDS",
        provider_reference="AIR-REF1",
        title="Flight AF100",
        location="Paris",
        start_time=datetime(2027, 5, 10, 8, 0),
        end_time=datetime(2027, 5, 10, 12, 0),
        amount=1000.0,
        booking_status=BookingStatus.CONFIRMED.value,
        cancellation_deadline=deadline,
        flight_number="AF100",
        origin_airport="JFK",
        destination_airport="CDG",
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)

    # 1. Before deadline -> 100%
    amt_before, pct_before, _ = booking.compute_refund(at_time=deadline - timedelta(hours=1))
    assert amt_before == 1000.0
    assert pct_before == 100.0

    # 2. Within 48h after deadline -> 50%
    amt_partial, pct_partial, _ = booking.compute_refund(at_time=deadline + timedelta(hours=24))
    assert amt_partial == 500.0
    assert pct_partial == 50.0

    # 3. After 48h grace window -> 0%
    amt_late, pct_late, _ = booking.compute_refund(at_time=deadline + timedelta(hours=49))
    assert amt_late == 0.0
    assert pct_late == 0.0
