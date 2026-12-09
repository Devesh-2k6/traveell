"""Unit tests for ItineraryValidator consistency, overlap, completeness, and date alignment."""

from datetime import date, datetime, timedelta

from app.models.domain import FlightBooking, HotelBooking, ItineraryItem
from app.models.state_machines import BookingStatus
from app.services.validator import ItineraryValidator


def test_overlap_and_completeness_validation(db_session, sample_context):
    trip = sample_context["trip"]
    itin = trip.itinerary

    # Day 1: two overlapping activities
    d1 = datetime(2027, 5, 10, 9, 0)
    db_session.add_all([
        ItineraryItem(
            itinerary_id=itin.itinerary_id,
            trip_id=trip.trip_id,
            item_type="ACTIVITY",
            title="Museum A",
            location="Paris Center",
            start_time=d1,
            end_time=d1 + timedelta(hours=3),
            day_number=1,
        ),
        ItineraryItem(
            itinerary_id=itin.itinerary_id,
            trip_id=trip.trip_id,
            item_type="ACTIVITY",
            title="Museum B",
            location="Paris Center",
            start_time=d1 + timedelta(hours=2),
            end_time=d1 + timedelta(hours=4),
            day_number=1,
        ),
    ])
    db_session.commit()
    db_session.refresh(trip)

    report = ItineraryValidator(db_session).validate_trip(trip)
    assert not report.is_valid
    assert any("Time overlap" in c for c in report.conflicts)
    # 1 out of 3 days covered = 33.33%
    assert report.completeness_pct == 33.33


def test_hotel_must_cover_flight_dates(db_session, sample_context):
    trip = sample_context["trip"]
    user = sample_context["user"]

    flight = FlightBooking(
        trip_id=trip.trip_id,
        traveller_id=user.traveller_id,
        provider_name="SkyLink GDS",
        provider_reference="AIR-1",
        title="Flight In",
        location="Paris",
        start_time=datetime(2027, 5, 10, 8, 0),
        end_time=datetime(2027, 5, 10, 12, 0),
        amount=500.0,
        booking_status=BookingStatus.CONFIRMED.value,
        cancellation_deadline=datetime(2027, 5, 8, 8, 0),
        flight_number="AF100",
        origin_airport="JFK",
        destination_airport="CDG",
    )
    # Hotel check-in is May 11 (misses May 10 arrival!)
    hotel = HotelBooking(
        trip_id=trip.trip_id,
        traveller_id=user.traveller_id,
        provider_name="StayConnect Hub",
        provider_reference="HTL-1",
        title="Hotel Paris",
        location="Paris",
        start_time=datetime(2027, 5, 11, 14, 0),
        end_time=datetime(2027, 5, 12, 11, 0),
        amount=300.0,
        booking_status=BookingStatus.CONFIRMED.value,
        cancellation_deadline=datetime(2027, 5, 9, 14, 0),
        hotel_name="Hotel Paris",
        check_in_date=date(2027, 5, 11),
        check_out_date=date(2027, 5, 12),
    )
    db_session.add_all([flight, hotel])
    db_session.commit()
    db_session.refresh(trip)

    report = ItineraryValidator(db_session).validate_trip(trip)
    assert not report.is_valid
    assert any("Hotel check-in" in c for c in report.conflicts)
