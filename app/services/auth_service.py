"""Authentication, password hashing, and JWT/cookie dependency helpers."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.domain import Traveller
from app.models.exceptions import AuthorizationError, DomainError
from app.repositories.repos import TravellerRepository
from app.schemas.schemas import TravellerRegister

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    return pwd_context.verify(plain_password, password_hash)


def create_access_token(traveller_id: int, email: str, role: str) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(traveller_id),
        "email": email,
        "role": role,
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


class AuthService:
    """Handles user registration, authentication, and profile updates."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = TravellerRepository(db)

    def register(self, data: TravellerRegister, role: str = "TRAVELLER") -> Traveller:
        existing = self.repo.get_by_email(data.email)
        if existing:
            raise DomainError("Email is already registered", status_code=409)
        traveller = Traveller(
            email=data.email,
            password_hash=hash_password(data.password),
            full_name=data.full_name,
            phone=data.phone,
            role=role,
            budget_min=data.budget_min,
            budget_max=data.budget_max,
            travel_style=data.travel_style,
            food_preferences=data.food_preferences,
            accessibility_needs=data.accessibility_needs,
        )
        self.repo.save(traveller)
        self.db.commit()
        self.db.refresh(traveller)
        return traveller

    def authenticate(self, email: str, password: str) -> tuple[Traveller, str]:
        traveller = self.repo.get_by_email(email)
        if not traveller or not verify_password(password, traveller.password_hash):
            raise DomainError("Invalid email or password", status_code=401)
        token = create_access_token(traveller.traveller_id, traveller.email, traveller.role)
        return traveller, token


def get_current_user_optional(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[Traveller]:
    token: Optional[str] = None
    if credentials and credentials.credentials:
        token = credentials.credentials
    elif "access_token" in request.cookies:
        token = request.cookies.get("access_token")
    if not token:
        return None
    payload = decode_token(token)
    if not payload or "sub" not in payload:
        return None
    repo = TravellerRepository(db)
    return repo.get_by_id(int(payload["sub"]))


def get_current_user(
    user: Optional[Traveller] = Depends(get_current_user_optional),
) -> Traveller:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return user


def require_admin(user: Traveller = Depends(get_current_user)) -> Traveller:
    if user.role != "ADMIN":
        raise AuthorizationError("Admin privileges required")
    return user
