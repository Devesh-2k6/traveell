"""FastAPI application entry point, lifespan, logging, and router registration."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import init_db
from app.models.exceptions import DomainError, ValidationConflictError
from app.routers import (
    admin,
    auth,
    bookings,
    dashboard,
    destinations,
    disruptions,
    expenses,
    health,
    pages,
    rebooking,
    travellers,
    trips,
)
from app.scheduler import start_scheduler, stop_scheduler

settings = get_settings()

# Configure file & console logging
log_path = Path(settings.LOG_FILE)
log_path.parent.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(log_path, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("travel_app")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    start_scheduler()
    logger.info("Application started in %s mode", settings.APP_ENV)
    try:
        yield
    finally:
        stop_scheduler()
        logger.info("Application shutdown complete")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="OOAD Capstone: Personalized Travel Itinerary and Real-Time Trip Disruption Management System",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.exception_handler(ValidationConflictError)
async def validation_conflict_handler(_request: Request, exc: ValidationConflictError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "conflicts": exc.conflicts},
    )


@app.exception_handler(DomainError)
async def domain_error_handler(_request: Request, exc: DomainError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message},
    )


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(travellers.router)
app.include_router(destinations.router)
app.include_router(trips.router)
app.include_router(bookings.router)
app.include_router(disruptions.router)
app.include_router(rebooking.router)
app.include_router(expenses.router)
app.include_router(dashboard.router)
app.include_router(admin.router)
app.include_router(pages.router)
