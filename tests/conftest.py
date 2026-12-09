"""Shared pytest fixtures for isolated in-memory SQLite testing."""

from datetime import date, datetime, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.domain import (
    CancellationPolicy,
    Destination,
    Itinerary,
    Traveller,
    Trip,
)
from app.services.auth_service import hash_password


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def sample_context(db_session: Session) -> dict:
    user = Traveller(
        email="tester@example.com",
        password_hash=hash_password("secret123"),
        full_name="Test Traveller",
        role="TRAVELLER",
    )
    admin = Traveller(
        email="admin@example.com",
        password_hash=hash_password("admin123"),
        full_name="Test Admin",
        role="ADMIN",
    )
    dest = Destination(
        name="Paris",
        city="Paris",
        country="France",
        region="Europe",
        best_season="Spring",
        avg_daily_budget=200.0,
        interests="Culture,Food",
        description="Test destination",
    )
    p_flight = CancellationPolicy(
        name="Flight Policy",
        booking_type="FLIGHT",
        full_refund_hours_before=48,
        partial_refund_pct=50.0,
        partial_window_hours=48,
    )
    p_hotel = CancellationPolicy(
        name="Hotel Policy",
        booking_type="HOTEL",
        full_refund_hours_before=24,
        partial_refund_pct=50.0,
        partial_window_hours=48,
    )
    db_session.add_all([user, admin, dest, p_flight, p_hotel])
    db_session.flush()

    start = date(2027, 5, 10)
    end = date(2027, 5, 12)
    trip = Trip(
        traveller_id=user.traveller_id,
        destination_id=dest.destination_id,
        title="Paris Test Trip",
        start_date=start,
        end_date=end,
        budget=2500.0,
    )
    db_session.add(trip)
    db_session.flush()
    itin = Itinerary(trip_id=trip.trip_id)
    db_session.add(itin)
    db_session.commit()
    db_session.refresh(trip)
    return {
        "user": user,
        "admin": admin,
        "dest": dest,
        "trip": trip,
        "p_flight": p_flight,
        "p_hotel": p_hotel,
    }
