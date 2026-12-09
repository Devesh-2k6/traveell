"""Idempotent database seed script for development and demo scenarios.

Seeds:
- 1 Admin (admin@voyageguard.com / admin123)
- 3 Travellers (alice@example.com, bob@example.com, carol@example.com / password123)
- 15 Destinations with Attractions
- 3 CancellationPolicies
- 5 Sample Trips with Bookings in different states (CONFIRMED, DISRUPTED, CANCELLED, COMPLETED, REBOOKED)
- Sample Expenses, Notifications, Disruptions, and HealthCheckLog entries
"""

import json
from datetime import date, datetime, timedelta

from sqlalchemy import select

from app.database import SessionLocal, init_db
from app.models.domain import (
    ActivityBooking,
    Attraction,
    BookingStatusHistory,
    CancellationPolicy,
    ChangeRequestLog,
    Destination,
    Disruption,
    Expense,
    FlightBooking,
    HealthCheckLog,
    HotelBooking,
    Itinerary,
    ItineraryItem,
    Notification,
    Payment,
    Traveller,
    Trip,
    utcnow,
)
from app.models.state_machines import BookingStatus, TripStatus
from app.services.auth_service import hash_password


DESTINATIONS_DATA = [
    ("Paris", "Paris", "France", "Europe", "Spring", 220, "Culture,Food,Art", "City of Light famous for museums, cafes, and riverside architecture.", "Hotel Le Marais, Grand Louvre Suites", "CDG Express, Paris Metro", "/static/img/destinations/paris.jpg", [("Louvre Museum", "Museum", 22, 3.5), ("Eiffel Tower", "Landmark", 30, 2.0)]),
    ("Tokyo", "Tokyo", "Japan", "Asia", "Spring", 200, "Culture,Food,Tech", "Vibrant metropolis blending ancient shrines with neon skyscrapers.", "Shinjuku Granbell, Park Hyatt Tokyo", "Narita Express, JR Yamanote Line", "/static/img/destinations/tokyo.jpg", [("Senso-ji Temple", "Heritage", 0, 2.0), ("teamLab Planets", "Art", 28, 2.5)]),
    ("Rome", "Rome", "Italy", "Europe", "Autumn", 180, "History,Food,Culture", "Eternal City packed with Roman ruins, piazzas, and trattorias.", "Hotel Artemide, Pantheon Boutique", "Leonardo Express, Metro A/B", "/static/img/destinations/rome.jpg", [("Colosseum", "History", 20, 3.0), ("Vatican Museums", "Art", 25, 3.5)]),
    ("New York", "New York", "USA", "North America", "Autumn", 280, "Food,Art,Shopping", "Global hub for Broadway, museums, parks, and diverse neighborhoods.", "The Beekman, Midtown Plaza", "AirTrain JFK, NYC Subway", "/static/img/destinations/new_york.jpg", [("Central Park", "Nature", 0, 2.5), ("Metropolitan Museum", "Museum", 30, 3.0)]),
    ("Barcelona", "Barcelona", "Spain", "Europe", "Summer", 175, "Beach,Architecture,Food", "Mediterranean coastal city renowned for Gaudi architecture and tapas.", "Hotel Arts, Gothic Quarter Inn", "Aerobus, Barcelona Metro", "/static/img/destinations/barcelona.jpg", [("Sagrada Familia", "Architecture", 28, 2.0), ("Park Guell", "Park", 12, 2.0)]),
    ("Kyoto", "Kyoto", "Japan", "Asia", "Autumn", 165, "Culture,Nature,History", "Japan's historic heart of zen gardens, bamboo groves, and tea houses.", "Kyoto Ryokan Hana, Mitsui Garden", "Haruka Express, Kyoto Bus", "/static/img/destinations/kyoto.jpg", [("Fushimi Inari Shrine", "Heritage", 0, 2.5), ("Arashiyama Bamboo Grove", "Nature", 0, 2.0)]),
    ("London", "London", "United Kingdom", "Europe", "Summer", 240, "History,Culture,Theatre", "Historic capital offering world-class museums, theatre, and royal parks.", "Covent Garden Hotel, Southbank Inn", "Heathrow Express, London Underground", "/static/img/destinations/london.jpg", [("British Museum", "Museum", 0, 3.0), ("Tower of London", "History", 35, 2.5)]),
    ("Bangkok", "Bangkok", "Thailand", "Asia", "Winter", 95, "Food,Culture,Shopping", "Bustling street-food paradise with ornate temples and floating markets.", "Riverside Siam Hotel, Sukhumvit Suites", "Airport Rail Link, BTS Skytrain", "/static/img/destinations/bangkok.jpg", [("Grand Palace", "Heritage", 15, 2.5), ("Chatuchak Market", "Shopping", 10, 3.0)]),
    ("Bali", "Ubud", "Indonesia", "Asia", "Summer", 110, "Nature,Wellness,Beach", "Tropical island escape with terraced rice paddies, temples, and surf.", "Ubud Canopy Resort, Seminyak Villa", "Private Driver, Grab", "/static/img/destinations/bali.jpg", [("Tegallalang Rice Terraces", "Nature", 5, 2.0), ("Uluwatu Temple", "Heritage", 10, 2.5)]),
    ("Sydney", "Sydney", "Australia", "Oceania", "Spring", 230, "Beach,Nature,Food", "Harbor city famed for its Opera House, coastal walks, and beaches.", "Harbour Rocks Hotel, Bondi Retreat", "Sydney Trains, Ferries", "/static/img/destinations/sydney.jpg", [("Sydney Opera House", "Culture", 45, 2.0), ("Bondi to Coogee Walk", "Nature", 0, 2.5)]),
    ("Cairo", "Cairo", "Egypt", "Africa", "Winter", 105, "History,Culture,Adventure", "Gateway to the Giza Pyramids and millennia of pharaonic heritage.", "Nile Kempinski, Giza View Inn", "Cairo Metro, Ride-share", "/static/img/destinations/cairo.jpg", [("Pyramids of Giza", "History", 25, 4.0), ("Egyptian Museum", "Museum", 15, 3.0)]),
    ("Reykjavik", "Reykjavik", "Iceland", "Europe", "Winter", 260, "Nature,Adventure,Wellness", "Nordic capital launching into geothermal lagoons, glaciers, and aurora.", "Center Hotels Midgardur, Borg Hotel", "Flybus, Rental Car", "/static/img/destinations/reykjavik.jpg", [("Blue Lagoon", "Wellness", 85, 3.5), ("Golden Circle Tour", "Nature", 95, 6.0)]),
    ("Cusco", "Cusco", "Peru", "South America", "Winter", 120, "History,Adventure,Nature", "High-altitude Andean city serving as gateway to Machu Picchu.", "Palacio del Inka, Plaza Boutique", "PeruRail, Collectivo", "/static/img/destinations/cusco.jpg", [("Machu Picchu", "History", 65, 6.0), ("Sacsayhuaman", "History", 20, 2.0)]),
    ("Dubai", "Dubai", "UAE", "Middle East", "Winter", 250, "Luxury,Shopping,Adventure", "Futuristic desert metropolis with record-breaking towers and dunes.", "Address Downtown, Marina View", "Dubai Metro, Taxi", "/static/img/destinations/dubai.jpg", [("Burj Khalifa", "Landmark", 45, 2.0), ("Desert Safari", "Adventure", 75, 5.0)]),
    ("Lisbon", "Lisbon", "Portugal", "Europe", "Spring", 155, "Food,History,Culture", "Sun-drenched hillside city with historic trams, fado, and ocean views.", "AlmaLusa Baixa, Chiado Suites", "Aerobus, Tram 28", "/static/img/destinations/lisbon.jpg", [("Belem Tower", "History", 12, 2.0), ("Alfama Walking Tour", "Culture", 20, 2.5)]),
]


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        if db.scalar(select(Traveller).where(Traveller.email == "admin@voyageguard.com")):
            print("Database already seeded.")
            return

        # 1. Users
        admin = Traveller(
            email="admin@voyageguard.com",
            password_hash=hash_password("admin123"),
            full_name="System Admin",
            phone="+1-555-0001",
            role="ADMIN",
            travel_style="BALANCED",
        )
        alice = Traveller(
            email="alice@example.com",
            password_hash=hash_password("password123"),
            full_name="Alice Johnson",
            phone="+1-555-0101",
            role="TRAVELLER",
            budget_min=1000,
            budget_max=5000,
            travel_style="CULTURAL",
            food_preferences="Vegetarian",
        )
        bob = Traveller(
            email="bob@example.com",
            password_hash=hash_password("password123"),
            full_name="Bob Smith",
            phone="+1-555-0102",
            role="TRAVELLER",
            budget_min=500,
            budget_max=3000,
            travel_style="ADVENTURE",
        )
        carol = Traveller(
            email="carol@example.com",
            password_hash=hash_password("password123"),
            full_name="Carol Lee",
            phone="+1-555-0103",
            role="TRAVELLER",
            budget_min=1500,
            budget_max=7000,
            travel_style="LUXURY",
            accessibility_needs="Step-free access",
        )
        db.add_all([admin, alice, bob, carol])
        db.flush()

        # 2. Cancellation Policies
        p_flight = CancellationPolicy(name="Standard Flight Policy", booking_type="FLIGHT", full_refund_hours_before=48, partial_refund_pct=50.0, partial_window_hours=48)
        p_hotel = CancellationPolicy(name="Flexible Hotel Policy", booking_type="HOTEL", full_refund_hours_before=24, partial_refund_pct=50.0, partial_window_hours=48)
        p_act = CancellationPolicy(name="Activity 24h Policy", booking_type="ACTIVITY", full_refund_hours_before=24, partial_refund_pct=50.0, partial_window_hours=48)
        db.add_all([p_flight, p_hotel, p_act])
        db.flush()

        # 3. 15 Destinations + Attractions
        destinations: list[Destination] = []
        for name, city, country, region, season, budget, interests, desc, hotels, transport, image_url, attrs in DESTINATIONS_DATA:
            dest = Destination(
                name=name,
                city=city,
                country=country,
                region=region,
                best_season=season,
                avg_daily_budget=budget,
                interests=interests,
                description=desc,
                sample_hotels=hotels,
                transport_options=transport,
                image_url=image_url,
            )
            for aname, acat, acost, adur in attrs:
                dest.attractions.append(Attraction(name=aname, category=acat, estimated_cost=acost, duration_hours=adur, description=f"Popular {acat.lower()} in {city}."))
            db.add(dest)
            destinations.append(dest)
        db.flush()

        # 4. 5 Sample Trips + Bookings in different states
        today = date.today()
        t1_start = today + timedelta(days=14)
        t1_end = today + timedelta(days=17)

        # Trip 1 (Alice - Paris - CONFIRMED & ready for 3-hour delay demo)
        trip1 = Trip(
            traveller_id=alice.traveller_id,
            destination_id=destinations[0].destination_id,
            title="Paris Cultural Escape",
            start_date=t1_start,
            end_date=t1_end,
            budget=3200.0,
            status=TripStatus.PLANNED.value,
        )
        db.add(trip1)
        db.flush()
        itin1 = Itinerary(trip_id=trip1.trip_id, completeness_pct=100.0, is_consistent=True, last_validated_at=utcnow())
        db.add(itin1)
        db.flush()

        for d_idx in range(4):
            day_dt = datetime.combine(t1_start + timedelta(days=d_idx), datetime.min.time())
            db.add(
                ItineraryItem(
                    itinerary_id=itin1.itinerary_id,
                    trip_id=trip1.trip_id,
                    item_type="FLIGHT" if d_idx == 0 else ("TRANSFER" if d_idx == 3 else "ACTIVITY"),
                    title=["Flight AF102 JFK->CDG", "Louvre Museum Tour", "Eiffel Tower & Seine Cruise", "CDG Express Departure"][d_idx],
                    location=["CDG Airport", "Paris City Center", "Paris City Center", "CDG Airport"][d_idx],
                    start_time=day_dt + timedelta(hours=9),
                    end_time=day_dt + timedelta(hours=12),
                    day_number=d_idx + 1,
                    estimated_cost=[650.0, 22.0, 45.0, 25.0][d_idx],
                )
            )

        b1_flight = FlightBooking(
            trip_id=trip1.trip_id,
            traveller_id=alice.traveller_id,
            policy_id=p_flight.policy_id,
            provider_name="SkyLink GDS",
            provider_reference="AIR-DEMO101",
            provider_confirmed_snapshot=json.dumps({"title": "Flight AF102 JFK -> CDG", "amount": 650.0}),
            title="Flight AF102 JFK -> CDG",
            location="Paris",
            start_time=datetime.combine(t1_start, datetime.min.time()) + timedelta(hours=8),
            end_time=datetime.combine(t1_start, datetime.min.time()) + timedelta(hours=13),
            amount=650.0,
            booking_status=BookingStatus.CONFIRMED.value,
            cancellation_deadline=datetime.combine(t1_start, datetime.min.time()) - timedelta(days=2),
            flight_number="AF102",
            origin_airport="JFK",
            destination_airport="CDG",
            seat_class="ECONOMY",
        )
        b1_hotel = HotelBooking(
            trip_id=trip1.trip_id,
            traveller_id=alice.traveller_id,
            policy_id=p_hotel.policy_id,
            provider_name="StayConnect Hub",
            provider_reference="HTL-DEMO102",
            provider_confirmed_snapshot=json.dumps({"title": "Hotel Le Marais (Deluxe)", "amount": 900.0}),
            title="Hotel Le Marais (Deluxe)",
            location="Paris",
            start_time=datetime.combine(t1_start, datetime.min.time()) + timedelta(hours=14),
            end_time=datetime.combine(t1_end, datetime.min.time()) + timedelta(hours=11),
            amount=900.0,
            booking_status=BookingStatus.CONFIRMED.value,
            cancellation_deadline=datetime.combine(t1_start, datetime.min.time()) - timedelta(days=1),
            hotel_name="Hotel Le Marais",
            room_type="DELUXE",
            check_in_date=t1_start,
            check_out_date=t1_end,
        )
        b1_act = ActivityBooking(
            trip_id=trip1.trip_id,
            traveller_id=alice.traveller_id,
            policy_id=p_act.policy_id,
            provider_name="LocalPass Experiences",
            provider_reference="ACT-DEMO103",
            provider_confirmed_snapshot=json.dumps({"title": "Louvre Guided Tour", "amount": 65.0}),
            title="Louvre Guided Tour",
            location="Paris",
            start_time=datetime.combine(t1_start + timedelta(days=1), datetime.min.time()) + timedelta(hours=10),
            end_time=datetime.combine(t1_start + timedelta(days=1), datetime.min.time()) + timedelta(hours=13),
            amount=65.0,
            booking_status=BookingStatus.CONFIRMED.value,
            cancellation_deadline=datetime.combine(t1_start, datetime.min.time()),
            activity_name="Louvre Guided Tour",
            venue="Louvre Museum",
            participants=1,
        )
        db.add_all([b1_flight, b1_hotel, b1_act])
        db.flush()

        for b in [b1_flight, b1_hotel, b1_act]:
            db.add(BookingStatusHistory(booking_id=b.booking_id, from_status="PENDING", to_status="CONFIRMED", reason="Initial seed confirmation"))
            db.add(Payment(booking_id=b.booking_id, amount=b.amount, payment_status="PAID", transaction_ref=f"TXN-SEED-{b.booking_id}"))

        db.add_all([
            Expense(trip_id=trip1.trip_id, traveller_id=alice.traveller_id, category="FLIGHT", description="Round-trip Flight", planned_amount=700, actual_amount=650, expense_date=t1_start),
            Expense(trip_id=trip1.trip_id, traveller_id=alice.traveller_id, category="HOTEL", description="3 Nights Le Marais", planned_amount=950, actual_amount=900, expense_date=t1_start),
            Expense(trip_id=trip1.trip_id, traveller_id=alice.traveller_id, category="FOOD", description="Bistro & Cafes", planned_amount=300, actual_amount=240, expense_date=t1_start + timedelta(days=1)),
        ])

        # Trip 2 (Alice - Tokyo - with an active DISRUPTED booking)
        t2_start = today + timedelta(days=30)
        t2_end = today + timedelta(days=34)
        trip2 = Trip(traveller_id=alice.traveller_id, destination_id=destinations[1].destination_id, title="Tokyo Spring Adventure", start_date=t2_start, end_date=t2_end, budget=4200.0, status=TripStatus.PLANNED.value)
        db.add(trip2)
        db.flush()
        db.add(Itinerary(trip_id=trip2.trip_id, completeness_pct=50.0, is_consistent=False, last_validated_at=utcnow()))
        b2_flight = FlightBooking(
            trip_id=trip2.trip_id, traveller_id=alice.traveller_id, policy_id=p_flight.policy_id,
            provider_name="SkyLink GDS", provider_reference="AIR-TYO201",
            title="Flight JL005 JFK -> HND", location="Tokyo",
            start_time=datetime.combine(t2_start, datetime.min.time()) + timedelta(hours=11),
            end_time=datetime.combine(t2_start + timedelta(days=1), datetime.min.time()) + timedelta(hours=14),
            amount=1100.0, booking_status=BookingStatus.DISRUPTED.value,
            cancellation_deadline=datetime.combine(t2_start, datetime.min.time()) - timedelta(days=2),
            flight_number="JL005", origin_airport="JFK", destination_airport="HND",
        )
        db.add(b2_flight)
        db.flush()
        dis2 = Disruption(
            trip_id=trip2.trip_id, booking_id=b2_flight.booking_id, disruption_type="FLIGHT_DELAY",
            delay_minutes=150, severity="HIGH", description="Carrier schedule delay on JL005 (150 mins)", source="POLL_FEED",
        )
        db.add(dis2)
        db.flush()
        db.add(Notification(
            traveller_id=alice.traveller_id, disruption_id=dis2.disruption_id, channel="IN_APP",
            subject="[HIGH] FLIGHT_DELAY on Trip 'Tokyo Spring Adventure'",
            message="Flight JL005 delayed by 150 minutes. Open Disruption to select an alternative.",
            delivery_status="DELIVERED", sent_at=utcnow(), delivered_at=utcnow(),
        ))

        # Trip 3 (Bob - Rome - COMPLETED)
        t3_start = today - timedelta(days=20)
        t3_end = today - timedelta(days=17)
        trip3 = Trip(traveller_id=bob.traveller_id, destination_id=destinations[2].destination_id, title="Rome Heritage Weekend", start_date=t3_start, end_date=t3_end, budget=1800.0, status=TripStatus.COMPLETED.value)
        db.add(trip3)
        db.flush()
        db.add(Itinerary(trip_id=trip3.trip_id, completeness_pct=100.0, is_consistent=True, last_validated_at=utcnow()))
        db.add(HotelBooking(
            trip_id=trip3.trip_id, traveller_id=bob.traveller_id, policy_id=p_hotel.policy_id,
            provider_name="StayConnect Hub", provider_reference="HTL-ROM301",
            title="Hotel Artemide Rome", location="Rome",
            start_time=datetime.combine(t3_start, datetime.min.time()) + timedelta(hours=15),
            end_time=datetime.combine(t3_end, datetime.min.time()) + timedelta(hours=11),
            amount=540.0, booking_status=BookingStatus.COMPLETED.value,
            cancellation_deadline=datetime.combine(t3_start, datetime.min.time()) - timedelta(days=1),
            hotel_name="Hotel Artemide", check_in_date=t3_start, check_out_date=t3_end,
        ))

        # Trip 4 (Bob - Barcelona - CANCELLED)
        t4_start = today + timedelta(days=45)
        t4_end = today + timedelta(days=48)
        trip4 = Trip(traveller_id=bob.traveller_id, destination_id=destinations[4].destination_id, title="Barcelona Summer Trip", start_date=t4_start, end_date=t4_end, budget=2000.0, status=TripStatus.CANCELLED.value)
        db.add(trip4)
        db.flush()
        db.add(Itinerary(trip_id=trip4.trip_id, completeness_pct=25.0, is_consistent=True, last_validated_at=utcnow()))
        db.add(ActivityBooking(
            trip_id=trip4.trip_id, traveller_id=bob.traveller_id, policy_id=p_act.policy_id,
            provider_name="LocalPass Experiences", provider_reference="ACT-BCN401",
            title="Sagrada Familia Skip-the-Line", location="Barcelona",
            start_time=datetime.combine(t4_start + timedelta(days=1), datetime.min.time()) + timedelta(hours=10),
            end_time=datetime.combine(t4_start + timedelta(days=1), datetime.min.time()) + timedelta(hours=12),
            amount=40.0, booking_status=BookingStatus.CANCELLED.value,
            cancellation_deadline=datetime.combine(t4_start, datetime.min.time()),
            activity_name="Sagrada Familia Tour",
        ))

        # Trip 5 (Carol - London - CONFIRMED)
        t5_start = today + timedelta(days=21)
        t5_end = today + timedelta(days=25)
        trip5 = Trip(traveller_id=carol.traveller_id, destination_id=destinations[6].destination_id, title="London Theatre & Museums", start_date=t5_start, end_date=t5_end, budget=3800.0, status=TripStatus.PLANNED.value)
        db.add(trip5)
        db.flush()
        db.add(Itinerary(trip_id=trip5.trip_id, completeness_pct=100.0, is_consistent=True, last_validated_at=utcnow()))
        db.add(HotelBooking(
            trip_id=trip5.trip_id, traveller_id=carol.traveller_id, policy_id=p_hotel.policy_id,
            provider_name="StayConnect Hub", provider_reference="HTL-LON501",
            provider_confirmed_snapshot=json.dumps({"title": "Covent Garden Hotel (Accessible)", "amount": 1400.0}),
            title="Covent Garden Hotel (Accessible)", location="London",
            start_time=datetime.combine(t5_start, datetime.min.time()) + timedelta(hours=14),
            end_time=datetime.combine(t5_end, datetime.min.time()) + timedelta(hours=11),
            amount=1400.0, booking_status=BookingStatus.CONFIRMED.value,
            cancellation_deadline=datetime.combine(t5_start, datetime.min.time()) - timedelta(days=1),
            hotel_name="Covent Garden Hotel", room_type="ACCESSIBLE_SUITE", check_in_date=t5_start, check_out_date=t5_end,
        ))

        # Seed initial change log and heartbeat
        db.add(ChangeRequestLog(trip_id=trip1.trip_id, change_type="SEED_INIT", success=True, message="Initial valid itinerary"))
        db.add(HealthCheckLog(status="UP", response_time_ms=2.4, checked_at=utcnow()))

        db.commit()
        print("Seeded database successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
