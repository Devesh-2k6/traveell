"""Server-rendered Jinja2 HTML page routes."""

from datetime import date, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.domain import Booking, Traveller, utcnow
from app.models.state_machines import BookingStatus, TripStatus
from app.repositories.repos import (
    BookingRepository,
    DestinationRepository,
    DisruptionRepository,
    NotificationRepository,
    RebookingRepository,
    TripRepository,
)
from app.services.analytics_service import AnalyticsService
from app.services.auth_service import get_current_user_optional
from app.services.cancellation_service import CancellationService
from app.services.expense_service import ExpenseService
from app.services.validator import ItineraryValidator

templates = Jinja2Templates(directory="app/templates")
router = APIRouter(include_in_schema=False)


def _require_login_redirect(user: Optional[Traveller]):
    if not user:
        return RedirectResponse(url="/login", status_code=302)
    return None


@router.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    user: Optional[Traveller] = Depends(get_current_user_optional),
):
    if user:
        return RedirectResponse(url="/dashboard", status_code=302)
    return RedirectResponse(url="/destinations", status_code=302)


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, user: Optional[Traveller] = Depends(get_current_user_optional)):
    return templates.TemplateResponse(request, "login.html", {"user": user})


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, user: Optional[Traveller] = Depends(get_current_user_optional)):
    return templates.TemplateResponse(request, "register.html", {"user": user})


@router.get("/profile", response_class=HTMLResponse)
def profile_page(
    request: Request,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    trips = TripRepository(db).list_by_traveller(user.traveller_id)
    return templates.TemplateResponse(request, "profile.html", {"user": user, "trips": trips})


@router.get("/destinations", response_class=HTMLResponse)
def destinations_page(
    request: Request,
    q: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    season: Optional[str] = Query(default=None),
    max_budget: Optional[str] = Query(default=None),
    interest: Optional[str] = Query(default=None),
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    parsed_budget = float(max_budget) if max_budget and max_budget.strip() else None
    destinations = DestinationRepository(db).search(
        q=q, country=country, season=season, max_budget=parsed_budget, interest=interest
    )
    return templates.TemplateResponse(
        request,
        "destinations.html",
        {
            "user": user,
            "destinations": destinations,
            "filters": {"q": q or "", "country": country or "", "season": season or "", "max_budget": max_budget or "", "interest": interest or ""},
        },
    )


@router.get("/destinations/{destination_id}", response_class=HTMLResponse)
def destination_detail_page(
    request: Request,
    destination_id: int,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    dest = DestinationRepository(db).get_by_id(destination_id)
    if not dest:
        return RedirectResponse(url="/destinations", status_code=302)
    return templates.TemplateResponse(request, "destination_detail.html", {"user": user, "destination": dest})


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(
    request: Request,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    trips = TripRepository(db).list_by_traveller(user.traveller_id)
    disruptions = DisruptionRepository(db).list_for_traveller(user.traveller_id)
    active_alerts = [d for d in disruptions if not d.is_resolved]
    today = date.today()
    now = utcnow()

    upcoming_trips = []
    upcoming_deadlines = []
    for t in trips:
        if t.status != TripStatus.CANCELLED.value and t.end_date >= today:
            spent = sum(float(e.actual_amount) for e in t.expenses)
            upcoming_trips.append(
                {
                    "trip": t,
                    "days_to_departure": max(0, (t.start_date - today).days),
                    "spent": round(spent, 2),
                    "budget_pct": min(100, round((spent / float(t.budget)) * 100, 1)) if float(t.budget) > 0 else 0,
                }
            )
        for b in t.bookings:
            if b.booking_status == BookingStatus.CONFIRMED.value and now <= b.cancellation_deadline <= now + timedelta(days=7):
                upcoming_deadlines.append(b)

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "user": user,
            "upcoming_trips": upcoming_trips,
            "active_alerts": active_alerts,
            "upcoming_deadlines": upcoming_deadlines,
            "bookings": BookingRepository(db).list_by_traveller(user.traveller_id),
        },
    )


@router.get("/trips", response_class=HTMLResponse)
def trips_page(
    request: Request,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    trips = TripRepository(db).list_by_traveller(user.traveller_id)
    destinations = DestinationRepository(db).search()
    return templates.TemplateResponse(
        request,
        "trips.html",
        {"user": user, "trips": trips, "destinations": destinations},
    )


@router.get("/trips/{trip_id}", response_class=HTMLResponse)
def trip_detail_page(
    request: Request,
    trip_id: int,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    trip = TripRepository(db).get_by_id(trip_id)
    if not trip or (trip.traveller_id != user.traveller_id and user.role != "ADMIN"):
        return RedirectResponse(url="/trips", status_code=302)
    validation = ItineraryValidator(db).validate_trip(trip, persist=False)
    items_by_day: dict[int, list] = {}
    if trip.itinerary:
        for item in sorted(trip.itinerary.items, key=lambda i: i.start_time):
            items_by_day.setdefault(item.day_number, []).append(item)
    return templates.TemplateResponse(
        request,
        "trip_detail.html",
        {
            "user": user,
            "trip": trip,
            "validation": validation,
            "items_by_day": items_by_day,
        },
    )


@router.get("/bookings", response_class=HTMLResponse)
def bookings_page(
    request: Request,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    bookings = BookingRepository(db).list_by_traveller(user.traveller_id)
    trips = TripRepository(db).list_by_traveller(user.traveller_id)
    return templates.TemplateResponse(
        request,
        "bookings.html",
        {"user": user, "bookings": bookings, "trips": trips, "now": utcnow()},
    )


@router.get("/bookings/{booking_id}/cancel", response_class=HTMLResponse)
def cancel_preview_page(
    request: Request,
    booking_id: int,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    booking = BookingRepository(db).get_by_id(booking_id)
    if not booking or (booking.traveller_id != user.traveller_id and user.role != "ADMIN"):
        return RedirectResponse(url="/bookings", status_code=302)
    preview = CancellationService(db).preview_refund(booking_id, user)
    return templates.TemplateResponse(
        request,
        "cancel_preview.html",
        {"user": user, "booking": booking, "preview": preview},
    )


@router.get("/bookings/{booking_id}/accommodation", response_class=HTMLResponse)
def accommodation_change_page(
    request: Request,
    booking_id: int,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    booking = BookingRepository(db).get_by_id(booking_id)
    if not booking or (booking.traveller_id != user.traveller_id and user.role != "ADMIN"):
        return RedirectResponse(url="/bookings", status_code=302)
    return templates.TemplateResponse(
        request,
        "accommodation_change.html",
        {"user": user, "booking": booking},
    )


@router.get("/alerts", response_class=HTMLResponse)
def alerts_page(
    request: Request,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    disruptions = DisruptionRepository(db).list_for_traveller(user.traveller_id)
    notifications = NotificationRepository(db).list_by_traveller(user.traveller_id)
    return templates.TemplateResponse(
        request,
        "alerts.html",
        {"user": user, "disruptions": disruptions, "notifications": notifications},
    )


@router.get("/disruptions/{disruption_id}", response_class=HTMLResponse)
def disruption_detail_page(
    request: Request,
    disruption_id: int,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    disruption = DisruptionRepository(db).get_by_id(disruption_id)
    if not disruption:
        return RedirectResponse(url="/alerts", status_code=302)
    booking = BookingRepository(db).get_by_id(disruption.booking_id)
    rebooking = RebookingRepository(db).get_by_disruption(disruption_id)
    return templates.TemplateResponse(
        request,
        "disruption_detail.html",
        {"user": user, "disruption": disruption, "booking": booking, "rebooking": rebooking},
    )


@router.get("/expenses", response_class=HTMLResponse)
def expenses_page(
    request: Request,
    trip_id: Optional[int] = Query(default=None),
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    trips = TripRepository(db).list_by_traveller(user.traveller_id)
    selected_trip_id = trip_id or (trips[0].trip_id if trips else None)
    report = ExpenseService(db).get_report(selected_trip_id, user) if selected_trip_id else None
    return templates.TemplateResponse(
        request,
        "expenses.html",
        {"user": user, "trips": trips, "selected_trip_id": selected_trip_id, "report": report},
    )


@router.get("/admin", response_class=HTMLResponse)
def admin_page(
    request: Request,
    user: Optional[Traveller] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if redir := _require_login_redirect(user):
        return redir
    if user.role != "ADMIN":
        return RedirectResponse(url="/dashboard", status_code=302)
    analytics = AnalyticsService(db)
    metrics = analytics.compute_metrics()
    volume_by_status = analytics.booking_volume_by_status()
    confirmed_bookings = list(
        db.scalars(select(Booking).where(Booking.booking_status == BookingStatus.CONFIRMED.value))
    )
    disruptions = DisruptionRepository(db).list_active()
    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "user": user,
            "metrics": metrics,
            "volume_by_status": volume_by_status,
            "confirmed_bookings": confirmed_bookings,
            "disruptions": disruptions,
            "settings": settings,
        },
    )
