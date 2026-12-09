"""Authentication REST API router."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.domain import Traveller
from app.schemas.schemas import TokenOut, TravellerLogin, TravellerOut, TravellerRegister
from app.services.auth_service import AuthService, get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenOut, status_code=201)
def register(
    data: TravellerRegister,
    response: Response,
    db: Session = Depends(get_db),
):
    svc = AuthService(db)
    user = svc.register(data)
    _, token = svc.authenticate(user.email, data.password)
    response.set_cookie(key="access_token", value=token, httponly=True, samesite="lax")
    return TokenOut(access_token=token, traveller=TravellerOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(
    data: TravellerLogin,
    response: Response,
    db: Session = Depends(get_db),
):
    svc = AuthService(db)
    user, token = svc.authenticate(data.email, data.password)
    response.set_cookie(key="access_token", value=token, httponly=True, samesite="lax")
    return TokenOut(access_token=token, traveller=TravellerOut.model_validate(user))


@router.post("/logout")
def logout(response: Response) -> dict:
    response.delete_cookie("access_token")
    return {"message": "Logged out"}


@router.get("/me", response_model=TravellerOut)
def me(current_user: Traveller = Depends(get_current_user)):
    return current_user
