"""ItineraryValidator enforcing schedule, date alignment, travel time, and completeness rules."""

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import Booking, Itinerary, ItineraryItem, Trip, utcnow
from app.models.state_machines import BookingStatus, TripStatus

# Simple travel-time lookup in minutes between location types/keywords
TRAVEL_TIME_MATRIX: dict[tuple[str, str], int] = {
    ("AIRPORT", "CITY"): 45,
    ("AIRPORT", "HOTEL"): 45,
    ("CITY", "AIRPORT"): 45,
    ("HOTEL", "AIRPORT"): 45,
    ("HOTEL", "ATTRACTION"): 25,
    ("ATTRACTION", "HOTEL"): 25,
    ("AIRPORT", "ATTRACTION"): 60,
}


def _classify_location(loc: str) -> str:
    upper = loc.upper()
    if "AIRPORT" in upper or "TERMINAL" in upper or len(upper.strip()) == 3:
        return "AIRPORT"
    if "HOTEL" in upper or "RESORT" in upper or "INN" in upper or "SUITES" in upper:
        return "HOTEL"
    return "CITY"


def estimate_travel_minutes(loc_a: str, loc_b: str) -> int:
    """Return minimum feasible travel time in minutes between two locations."""
    if loc_a.strip().lower() == loc_b.strip().lower():
        return 0
    cat_a = _classify_location(loc_a)
    cat_b = _classify_location(loc_b)
    if cat_a == cat_b:
        return 15
    return TRAVEL_TIME_MATRIX.get((cat_a, cat_b), 20)


@dataclass
class ValidationReport:
    is_valid: bool
    completeness_pct: float
    conflicts: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class ItineraryValidator:
    """Validates a Trip's Itinerary and Bookings against all 5 consistency rules."""

    def __init__(self, db: Session):
        self.db = db

    def validate_trip(self, trip: Trip, persist: bool = True) -> ValidationReport:
        conflicts: list[str] = []
        warnings: list[str] = []

        itinerary = trip.itinerary
        items: list[ItineraryItem] = sorted(
            itinerary.items if itinerary else [],
            key=lambda x: x.start_time,
        )

        # Rule 1: No two items for the same traveller overlap in time
        for idx in range(len(items) - 1):
            curr = items[idx]
            nxt = items[idx + 1]
            # Hotel stays span multiple days; check non-hotel item overlaps with other non-hotel items
            if curr.item_type == "HOTEL" or nxt.item_type == "HOTEL":
                continue
            if curr.end_time > nxt.start_time:
                conflicts.append(
                    f"Time overlap between '{curr.title}' ({curr.start_time:%H:%M}-{curr.end_time:%H:%M}) "
                    f"and '{nxt.title}' ({nxt.start_time:%H:%M}-{nxt.end_time:%H:%M})"
                )

        # Cross-trip overlap check for the same traveller
        other_trips = list(
            self.db.scalars(
                select(Trip).where(
                    Trip.traveller_id == trip.traveller_id,
                    Trip.trip_id != trip.trip_id,
                    Trip.status != TripStatus.CANCELLED.value,
                )
            )
        )
        for other in other_trips:
            if not (trip.end_date < other.start_date or trip.start_date > other.end_date):
                warnings.append(
                    f"Trip dates overlap with another trip '{other.title}' ({other.start_date} to {other.end_date})"
                )

        # Rule 2: Travel time between consecutive non-hotel items must be feasible
        non_hotel_items = [i for i in items if i.item_type != "HOTEL"]
        for idx in range(len(non_hotel_items) - 1):
            curr = non_hotel_items[idx]
            nxt = non_hotel_items[idx + 1]
            if curr.end_time <= nxt.start_time:
                gap_minutes = int((nxt.start_time - curr.end_time).total_seconds() // 60)
                needed = estimate_travel_minutes(curr.location, nxt.location)
                if gap_minutes < needed:
                    conflicts.append(
                        f"Insufficient travel time ({gap_minutes}m < {needed}m required) "
                        f"between '{curr.location}' and '{nxt.location}'"
                    )

        # Rule 3: Booking dates must fall within trip dates
        active_bookings = [
            b
            for b in trip.bookings
            if b.booking_status
            not in {BookingStatus.CANCELLED.value, BookingStatus.REBOOKED.value, BookingStatus.FAILED.value}
        ]
        for b in active_bookings:
            if b.start_time.date() < trip.start_date or b.end_time.date() > trip.end_date:
                conflicts.append(
                    f"Booking '{b.title}' ({b.start_time.date()} to {b.end_time.date()}) "
                    f"falls outside trip dates ({trip.start_date} to {trip.end_date})"
                )
            if b.booking_status == BookingStatus.DISRUPTED.value:
                conflicts.append(f"Booking '{b.title}' is currently DISRUPTED and requires recovery")

        # Rule 4: Hotel check-in/out dates must cover flight arrival and departure dates
        flights = [b for b in active_bookings if b.booking_type == "FLIGHT"]
        hotels = [b for b in active_bookings if b.booking_type == "HOTEL"]
        if flights and hotels:
            arrival_date = min(f.end_time.date() for f in flights)
            departure_date = max(f.start_time.date() for f in flights)
            min_checkin = min((h.check_in_date or h.start_time.date()) for h in hotels)
            max_checkout = max((h.check_out_date or h.end_time.date()) for h in hotels)
            if min_checkin > arrival_date:
                conflicts.append(
                    f"Hotel check-in ({min_checkin}) is after flight arrival ({arrival_date})"
                )
            if max_checkout < departure_date:
                conflicts.append(
                    f"Hotel check-out ({max_checkout}) is before flight departure ({departure_date})"
                )

        # Rule 5: Completeness check (every trip day has at least one item)
        total_days = max(1, trip.travel_duration)
        covered_days = {
            item.day_number for item in items if 1 <= item.day_number <= total_days
        }
        completeness_pct = round((len(covered_days) / total_days) * 100.0, 2)
        if completeness_pct < 100.0:
            missing_days = [d for d in range(1, total_days + 1) if d not in covered_days]
            warnings.append(f"Itinerary missing items on day(s): {missing_days}")

        is_valid = len(conflicts) == 0
        if persist and itinerary is not None:
            itinerary.completeness_pct = completeness_pct
            itinerary.is_consistent = is_valid
            itinerary.last_validated_at = utcnow()
            self.db.flush()

        return ValidationReport(
            is_valid=is_valid,
            completeness_pct=completeness_pct,
            conflicts=conflicts,
            warnings=warnings,
        )
