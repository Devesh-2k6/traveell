"""Tests for disruption impact analysis, observer fan-out, rebooking strategies, and metrics."""

from datetime import date, datetime, timedelta

from app.adapters.base import AlternativeOption
from app.models.domain import FlightBooking, HotelBooking
from app.models.state_machines import BookingStatus
from app.services.analytics_service import AnalyticsService
from app.services.disruption_service import DisruptionMonitor
from app.services.notification_service import NotificationService
from app.services.rebooking_service import RebookingService
from app.strategies import CheapestStrategy, ClosestToOriginalTimeStrategy, FastestStrategy


def test_strategy_ranking():
    base = datetime(2027, 5, 10, 10, 0)
    opts = [
        AlternativeOption("A", "P", "Expensive Fast Close", base + timedelta(minutes=15), base + timedelta(minutes=75), 500.0, 60, 15),
        AlternativeOption("B", "P", "Cheap Slow Far", base + timedelta(minutes=180), base + timedelta(minutes=360), 200.0, 180, 180),
        AlternativeOption("C", "P", "Mid Mid Mid", base + timedelta(minutes=60), base + timedelta(minutes=150), 350.0, 90, 60),
    ]
    assert [o.option_id for o in CheapestStrategy().rank(opts)] == ["B", "C", "A"]
    assert [o.option_id for o in FastestStrategy().rank(opts)] == ["A", "C", "B"]
    assert [o.option_id for o in ClosestToOriginalTimeStrategy().rank(opts)] == ["A", "C", "B"]


def test_disruption_impact_observer_rebooking_and_metrics(db_session, sample_context):
    trip = sample_context["trip"]
    user = sample_context["user"]

    flight = FlightBooking(
        trip_id=trip.trip_id,
        traveller_id=user.traveller_id,
        provider_name="SkyLink GDS",
        provider_reference="AIR-900",
        title="Flight AF900",
        location="Paris",
        start_time=datetime(2027, 5, 10, 8, 0),
        end_time=datetime(2027, 5, 10, 12, 0),
        amount=600.0,
        booking_status=BookingStatus.CONFIRMED.value,
        cancellation_deadline=datetime(2027, 5, 8, 8, 0),
        flight_number="AF900",
        origin_airport="JFK",
        destination_airport="CDG",
    )
    hotel = HotelBooking(
        trip_id=trip.trip_id,
        traveller_id=user.traveller_id,
        provider_name="StayConnect Hub",
        provider_reference="HTL-900",
        title="Hotel Le Marais",
        location="Paris",
        start_time=datetime(2027, 5, 10, 14, 0),
        end_time=datetime(2027, 5, 12, 11, 0),
        amount=400.0,
        booking_status=BookingStatus.CONFIRMED.value,
        cancellation_deadline=datetime(2027, 5, 9, 14, 0),
        hotel_name="Hotel Le Marais",
        check_in_date=date(2027, 5, 10),
        check_out_date=date(2027, 5, 12),
    )
    db_session.add_all([flight, hotel])
    db_session.commit()

    # 3-hour delay (180 mins) breaks 14:00 hotel check-in (12:00 + 3h = 15:00)
    monitor = DisruptionMonitor(db_session, observers=[NotificationService(db_session, failure_rate=0.0)])
    disruption = monitor.record_disruption(
        trip_id=trip.trip_id,
        booking_id=flight.booking_id,
        disruption_type="FLIGHT_DELAY",
        delay_minutes=180,
        source="MANUAL_ADMIN",
    )

    db_session.refresh(flight)
    db_session.refresh(hotel)
    assert flight.booking_status == BookingStatus.DISRUPTED.value
    assert hotel.booking_status == BookingStatus.DISRUPTED.value
    assert len(user.notifications) == 3  # IN_APP, EMAIL, SMS fan-out

    # Rebook using CHEAPEST strategy
    rb_svc = RebookingService(db_session)
    req = rb_svc.generate_options(disruption.disruption_id, user, strategy_name="CHEAPEST")
    assert req.rebooking_status == "OPTIONS_OFFERED"

    import json
    opts = json.loads(req.offered_options_json)
    assert len(opts) == 3
    # Cheapest is first
    assert opts[0]["price"] <= opts[1]["price"] <= opts[2]["price"]

    req_done, new_booking = rb_svc.accept_option(req.rebooking_id, opts[0]["option_id"], user)
    assert req_done.rebooking_status == "CONFIRMED"
    assert new_booking.booking_status == BookingStatus.CONFIRMED.value

    db_session.refresh(flight)
    db_session.refresh(disruption)
    assert flight.booking_status == BookingStatus.REBOOKED.value
    assert disruption.is_resolved is True

    # Verify metrics computation
    metrics = AnalyticsService(db_session).compute_metrics()
    assert metrics["alert_delivery_rate"] == 100.0
    assert metrics["booking_accuracy"] == 100.0
    assert metrics["booking_volume"] >= 3
