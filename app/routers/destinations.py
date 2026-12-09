"""Destination search and detail API router."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.exceptions import NotFoundError
from app.repositories.repos import DestinationRepository
from app.schemas.schemas import DestinationOut

router = APIRouter(prefix="/api/destinations", tags=["Destinations"])


@router.get("", response_model=list[DestinationOut])
def search_destinations(
    q: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    season: Optional[str] = Query(default=None),
    max_budget: Optional[float] = Query(default=None),
    interest: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return DestinationRepository(db).search(
        q=q, country=country, season=season, max_budget=max_budget, interest=interest
    )


@router.get("/{destination_id}", response_model=DestinationOut)
def get_destination(destination_id: int, db: Session = Depends(get_db)):
    dest = DestinationRepository(db).get_by_id(destination_id)
    if not dest:
        raise NotFoundError("Destination", destination_id)
    return dest
