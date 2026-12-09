"""Pydantic v2 schemas for API requests and responses."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth & Traveller ---
class TravellerRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    phone: Optional[str] = None
    budget_min: float = Field(default=500.0, ge=0)
    budget_max: float = Field(default=5000.0, ge=0)
    travel_style: str = "BALANCED"
    food_preferences: str = "NONE"
    accessibility_needs: str = "NONE"


class TravellerLogin(BaseModel):
    email: EmailStr
    password: str


class TravellerUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    phone: Optional[str] = None
    budget_min: Optional[float] = Field(default=None, ge=0)
    budget_max: Optional[float] = Field(default=None, ge=0)
    travel_style: Optional[str] = None
    food_preferences: Optional[str] = None
    accessibility_needs: Optional[str] = None


class TravellerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    traveller_id: int
    email: str
    full_name: str
    phone: Optional[str] = None
    role: str
    budget_min: float
    budget_max: float
    travel_style: str
    food_preferences: str
    accessibility_needs: str
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    traveller: TravellerOut


# --- Destination & Attraction ---
class AttractionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attraction_id: int
    destination_id: int
    name: str
    category: str
    estimated_cost: float
    duration_hours: float
    description: Optional[str] = None


class DestinationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    destination_id: int
    name: str
    city: str
    country: str
    region: Optional[str] = None
    best_season: str
    avg_daily_budget: float
    interests: str
    description: str
    sample_hotels: Optional[str] = None
    transport_options: Optional[str] = None
    image_url: Optional[str] = None
    attractions: list[AttractionOut] = []


# --- Trip & Itinerary ---
class TripCreate(BaseModel):
    destination_id: int
    title: str = Field(min_length=2, max_length=200)
    start_date: date
    end_date: date
    budget: float = Field(gt=0)
    notes: Optional[str] = None


class TripUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    budget: Optional[float] = Field(default=None, gt=0)
    notes: Optional[str] = None


class ItineraryItemCreate(BaseModel):
    item_type: Literal["FLIGHT", "HOTEL", "ACTIVITY", "TRANSFER"]
    title: str = Field(min_length=2, max_length=200)
    location: str = Field(min_length=2, max_length=150)
    start_time: datetime
    end_time: datetime
    estimated_cost: float = Field(default=0.0, ge=0)
    notes: Optional[str] = None


class ItineraryItemUpdate(BaseModel):
    title: Optional[str] = None
    location: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    estimated_cost: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = None


class ItineraryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    item_id: int
    itinerary_id: int
    trip_id: int
    item_type: str
    title: str
    location: str
    start_time: datetime
    end_time: datetime
    day_number: int
    estimated_cost: float
    notes: Optional[str] = None


class ItineraryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    itinerary_id: int
    trip_id: int
    completeness_pct: float
    is_consistent: bool
    last_validated_at: Optional[datetime] = None
    items: list[ItineraryItemOut] = []


class ValidationResultOut(BaseModel):
    is_valid: bool
    completeness_pct: float
    conflicts: list[str] = []
    warnings: list[str] = []


class TripOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    trip_id: int
    traveller_id: int
    destination_id: int
    title: str
    start_date: date
    end_date: date
    travel_duration: int
    budget: float
    status: str
    notes: Optional[str] = None
    created_at: datetime


# --- Bookings & Cancellation ---
class BookingCreate(BaseModel):
    trip_id: int
    booking_type: Literal["FLIGHT", "HOTEL", "ACTIVITY"]
    title: str = Field(min_length=2, max_length=200)
    location: str = Field(min_length=2, max_length=150)
    start_time: datetime
    end_time: datetime
    amount: float = Field(ge=0)
    # Optional type-specific fields
    flight_number: Optional[str] = None
    origin_airport: Optional[str] = None
    destination_airport: Optional[str] = None
    seat_class: Optional[str] = "ECONOMY"
    hotel_name: Optional[str] = None
    room_type: Optional[str] = "STANDARD"
    check_in_date: Optional[date] = None
    check_out_date: Optional[date] = None
    activity_name: Optional[str] = None
    venue: Optional[str] = None
    participants: Optional[int] = Field(default=1, ge=1)


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    booking_id: int
    trip_id: int
    traveller_id: int
    booking_type: str
    provider_name: str
    provider_reference: str
    title: str
    location: str
    start_time: datetime
    end_time: datetime
    amount: float
    currency: str
    booking_status: str
    cancellation_deadline: datetime
    replaced_by_booking_id: Optional[int] = None
    flight_number: Optional[str] = None
    origin_airport: Optional[str] = None
    destination_airport: Optional[str] = None
    hotel_name: Optional[str] = None
    room_type: Optional[str] = None
    check_in_date: Optional[date] = None
    check_out_date: Optional[date] = None
    activity_name: Optional[str] = None
    venue: Optional[str] = None
    participants: Optional[int] = None
    created_at: datetime


class CancelPreviewOut(BaseModel):
    booking_id: int
    booking_status: str
    original_amount: float
    refund_amount: float
    refund_pct: float
    cancellation_deadline: datetime
    policy_explanation: str


class AccommodationChangeRequest(BaseModel):
    new_check_in: date
    new_check_out: date
    new_hotel_name: Optional[str] = None
    new_room_type: Optional[str] = None


# --- Disruptions, Notifications & Rebooking ---
class DisruptionInjectRequest(BaseModel):
    trip_id: int
    booking_id: int
    disruption_type: Literal["FLIGHT_DELAY", "FLIGHT_CANCELLED", "HOTEL_UNAVAILABLE"]
    delay_minutes: int = Field(default=0, ge=0)
    description: Optional[str] = None


class DisruptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    disruption_id: int
    trip_id: int
    booking_id: int
    disruption_type: str
    delay_minutes: int
    severity: str
    description: str
    source: str
    is_resolved: bool
    detected_at: datetime
    resolved_at: Optional[datetime] = None


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    notification_id: int
    traveller_id: int
    disruption_id: Optional[int] = None
    channel: str
    subject: str
    message: str
    delivery_status: str
    is_read: bool
    created_at: datetime
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None


class RebookingOptionOut(BaseModel):
    option_id: str
    provider_name: str
    title: str
    start_time: datetime
    end_time: datetime
    price: float
    duration_minutes: int
    time_diff_minutes: int
    details: dict[str, Any] = {}


class RebookingRequestCreate(BaseModel):
    disruption_id: int
    strategy: Literal["CHEAPEST", "FASTEST", "CLOSEST_TIME"] = "CHEAPEST"


class RebookingAcceptRequest(BaseModel):
    option_id: str


class RebookingRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rebooking_id: int
    disruption_id: int
    booking_id: int
    traveller_id: int
    strategy_used: str
    rebooking_status: str
    new_booking_id: Optional[int] = None
    steps_taken: int
    requested_at: datetime
    resolved_at: Optional[datetime] = None
    options: list[RebookingOptionOut] = []


# --- Expenses & Metrics ---
class ExpenseCreate(BaseModel):
    trip_id: int
    category: Literal["FLIGHT", "HOTEL", "FOOD", "ACTIVITY", "TRANSFER", "OTHER"]
    description: str = Field(min_length=2, max_length=255)
    planned_amount: float = Field(default=0.0, ge=0)
    actual_amount: float = Field(default=0.0, ge=0)
    expense_date: date


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    expense_id: int
    trip_id: int
    traveller_id: int
    category: str
    description: str
    planned_amount: float
    actual_amount: float
    expense_date: date


class ExpenseReportOut(BaseModel):
    trip_id: int
    trip_budget: float
    total_planned: float
    total_actual: float
    budget_variance: float
    by_category: dict[str, dict[str, float]]


class MetricsOut(BaseModel):
    booking_accuracy: float
    itinerary_completeness: float
    itinerary_consistency: float
    successful_change_processing: float
    alert_delivery_rate: float
    notification_latency_sec: float
    rebooking_turnaround_time_sec: float
    planning_efficiency_sec: float
    planning_efficiency_steps: float
    disruption_recovery_time_sec: float
    application_uptime_pct: float
    booking_volume: int
