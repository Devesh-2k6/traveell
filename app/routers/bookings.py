"""Bookings, confirmation download, cancellation, and accommodation change API router."""

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.domain import Traveller
from app.models.exceptions import AuthorizationError, NotFoundError
from app.repositories.repos import BookingRepository
from app.schemas.schemas import (
    AccommodationChangeRequest,
    BookingCreate,
    BookingOut,
    CancelPreviewOut,
)
from app.services.auth_service import get_current_user
from app.services.booking_service import BookingService
from app.services.cancellation_service import CancellationService

router = APIRouter(prefix="/api/bookings", tags=["Bookings"])


@router.get("", response_model=list[BookingOut])
def list_bookings(
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return BookingRepository(db).list_by_traveller(current_user.traveller_id)


@router.post("", response_model=BookingOut, status_code=201)
def create_booking(
    data: BookingCreate,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return BookingService(db).create_and_confirm_booking(current_user, data)


@router.get("/{booking_id}", response_model=BookingOut)
def get_booking(
    booking_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = BookingRepository(db).get_by_id(booking_id)
    if not booking:
        raise NotFoundError("Booking", booking_id)
    if booking.traveller_id != current_user.traveller_id and current_user.role != "ADMIN":
        raise AuthorizationError("Not authorized")
    return booking


@router.get("/{booking_id}/confirmation", response_class=HTMLResponse)
def download_confirmation(
    booking_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = BookingRepository(db).get_by_id(booking_id)
    if not booking:
        raise NotFoundError("Booking", booking_id)
    if booking.traveller_id != current_user.traveller_id and current_user.role != "ADMIN":
        raise AuthorizationError("Not authorized")
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Booking Confirmation #{booking.booking_id}</title>
<style>body{{font-family:Arial,sans-serif;max-width:700px;margin:40px auto;padding:24px;border:1px solid #ddd;border-radius:8px;}}
h1{{color:#0d6efd;}} table{{width:100%;border-collapse:collapse;margin-top:16px;}} td{{padding:8px;border-bottom:1px solid #eee;}}</style>
</head><body>
<h1>Booking Confirmation</h1>
<p><strong>Reference:</strong> {booking.provider_reference} | <strong>Status:</strong> {booking.booking_status}</p>
<table>
<tr><td><strong>Booking ID</strong></td><td>{booking.booking_id}</td></tr>
<tr><td><strong>Trip ID</strong></td><td>{booking.trip_id}</td></tr>
<tr><td><strong>Type</strong></td><td>{booking.booking_type}</td></tr>
<tr><td><strong>Title</strong></td><td>{booking.title}</td></tr>
<tr><td><strong>Provider</strong></td><td>{booking.provider_name}</td></tr>
<tr><td><strong>Location</strong></td><td>{booking.location}</td></tr>
<tr><td><strong>Start</strong></td><td>{booking.start_time}</td></tr>
<tr><td><strong>End</strong></td><td>{booking.end_time}</td></tr>
<tr><td><strong>Amount Paid</strong></td><td>{booking.currency} {float(booking.amount):.2f}</td></tr>
<tr><td><strong>Cancellation Deadline</strong></td><td>{booking.cancellation_deadline}</td></tr>
</table>
</body></html>"""
    return HTMLResponse(
        content=html,
        headers={"Content-Disposition": f'attachment; filename="confirmation_{booking.booking_id}.html"'},
    )


@router.get("/{booking_id}/cancel-preview", response_model=CancelPreviewOut)
def cancel_preview(
    booking_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CancellationService(db).preview_refund(booking_id, current_user)


@router.post("/{booking_id}/cancel", response_model=dict)
def cancel_booking(
    booking_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking, refund_amt = CancellationService(db).cancel_booking(booking_id, current_user)
    return {
        "booking_id": booking.booking_id,
        "booking_status": booking.booking_status,
        "refund_amount": refund_amt,
    }


@router.put("/{booking_id}/accommodation", response_model=BookingOut)
def change_accommodation(
    booking_id: int,
    req: AccommodationChangeRequest,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return BookingService(db).change_accommodation(booking_id, current_user, req)
