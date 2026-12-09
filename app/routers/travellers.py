"""Traveller profile and trip history API router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.domain import Traveller
from app.repositories.repos import TravellerRepository, TripRepository
from app.schemas.schemas import TravellerOut, TravellerUpdate, TripOut
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api/travellers", tags=["Travellers"])


@router.get("/me", response_model=TravellerOut)
def get_profile(current_user: Traveller = Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=TravellerOut)
def update_profile(
    data: TravellerUpdate,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)
    TravellerRepository(db).save(current_user)
    db.commit()
    db.refresh(current_user)
    return current_user


@router.get("/me/history", response_model=list[TripOut])
def trip_history(
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TripRepository(db).list_by_traveller(current_user.traveller_id)
