# Personalized Travel Itinerary & Real-Time Trip Disruption Management System

An Object-Oriented Analysis and Design (OOAD) capstone web application implementing a closed-loop **Plan → Book → Monitor → Alert → Re-plan → Analyse** travel management platform.

## Architecture & OOAD Highlights
- **State Pattern**: `BookingStateMachine`, `TripStateMachine`, `RebookingStateMachine` (`app/models/state_machines.py`). Illegal transitions raise `InvalidTransitionError` (HTTP 409) and every booking transition is logged to `booking_status_history`.
- **Inheritance & Polymorphism**: Abstract `Booking` base class with `FlightBooking`, `HotelBooking`, `ActivityBooking` (`app/models/domain.py`).
- **Observer Pattern**: `DisruptionMonitor` (Subject) notifies `NotificationService` (in-app, email stub, SMS stub) and `ItineraryCheckerObserver` (`app/services/notification_service.py`, `app/services/disruption_service.py`).
- **Strategy Pattern**: `CheapestStrategy`, `FastestStrategy`, `ClosestToOriginalTimeStrategy` (`app/strategies/__init__.py`).
- **Adapter Pattern**: `ProviderAdapter` with configuration-swappable `MockAirlineAdapter`, `MockHotelAdapter`, `MockActivityAdapter` (`app/adapters/`).
- **Repository Pattern**: Data access separated from business services (`app/repositories/repos.py`).

## Quick Start (Local)

```bash
# 1. Create and activate virtual environment
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy environment configuration
cp .env.example .env

# 4. Seed the SQLite database (1 admin, 3 travellers, 15 destinations, 5 trips)
python -m simulation.seed_data

# 5. Run the application
uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000** (or **http://localhost:8000/docs** for OpenAPI Swagger UI).

### Demo Credentials
- **Traveller**: `alice@example.com` / `password123`
- **Admin**: `admin@voyageguard.com` / `admin123`

## Running with Docker (App + PostgreSQL 16)

```bash
docker compose up --build
```

## Running Tests

```bash
pytest -v
```

## Demo Script: 3-Hour Flight Delay → Alert → Rebooking → Recovery
1. Log in as **Admin** (`admin@voyageguard.com` / `admin123`) and navigate to **Admin & Metrics** (`/admin`).
2. Under **Inject Disruption**, select **Trip #1 | Booking #1 — Flight AF102 JFK -> CDG**, choose `FLIGHT_DELAY`, enter `180` minutes, and click **Inject Disruption & Notify**.
3. `DisruptionMonitor` marks Flight #1 and downstream Hotel #2 as `DISRUPTED`, notifies `NotificationService` (IN_APP, EMAIL, SMS) and `ItineraryCheckerObserver`.
4. Log in as **Alice** (`alice@example.com` / `password123`), open **Alerts** (`/alerts`), click **View & Rebook** on the new disruption.
5. Select a strategy (`CheapestStrategy`, `FastestStrategy`, or `ClosestToOriginalTimeStrategy`), click **Find Alternatives**, then click **Accept & Rebook**.
6. The old flight transitions `DISRUPTED -> REBOOKED`, a new `CONFIRMED` booking is created, the itinerary is revalidated, and **Admin & Metrics** (`/admin` or `GET /api/metrics`) updates recovery time, delivery rate, and turnaround metrics.

## UML Diagrams
All 9 Mermaid UML diagram source files are located in `docs/uml/`.
