"""Rebooking workflow API router."""

import json
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.domain import Traveller
from app.schemas.schemas import (
    BookingOut,
    RebookingAcceptRequest,
    RebookingOptionOut,
    RebookingRequestCreate,
    RebookingRequestOut,
)
from app.services.auth_service import get_current_user
from app.services.rebooking_service import RebookingService

router = APIRouter(prefix="/api/rebooking", tags=["Rebooking"])


@router.post("/options", response_model=RebookingRequestOut, status_code=201)
def request_rebooking_options(
    payload: RebookingRequestCreate,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = RebookingService(db).generate_options(
        disruption_id=payload.disruption_id,
        user=current_user,
        strategy_name=payload.strategy,
    )
    options = [RebookingOptionOut(**o) for o in json.loads(req.offered_options_json or "[]")]
    return RebookingRequestOut(
        rebooking_id=req.rebooking_id,
        disruption_id=req.disruption_id,
        booking_id=req.booking_id,
        traveller_id=req.traveller_id,
        strategy_used=req.strategy_used,
        rebooking_status=req.rebooking_status,
        new_booking_id=req.new_booking_id,
        steps_taken=req.steps_taken,
        requested_at=req.requested_at,
        resolved_at=req.resolved_at,
        options=options,
    )


@router.post("/{rebooking_id}/accept", response_model=dict)
def accept_rebooking_option(
    rebooking_id: int,
    payload: RebookingAcceptRequest,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req, new_booking = RebookingService(db).accept_option(
        rebooking_id=rebooking_id,
        option_id=payload.option_id,
        user=current_user,
    )
    return {
        "rebooking_id": req.rebooking_id,
        "rebooking_status": req.rebooking_status,
        "new_booking": BookingOut.model_validate(new_booking),
    }
