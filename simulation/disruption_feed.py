"""Mock external disruption feed polled every 30s by APScheduler."""

from typing import Any
from sqlalchemy.orm import Session

_PENDING_QUEUE: list[dict[str, Any]] = []


def push_disruption_event(
    trip_id: int,
    booking_id: int,
    disruption_type: str,
    delay_minutes: int = 0,
    description: str | None = None,
) -> None:
    """Queue a simulated provider disruption event for the next poll cycle."""
    _PENDING_QUEUE.append(
        {
            "trip_id": trip_id,
            "booking_id": booking_id,
            "disruption_type": disruption_type,
            "delay_minutes": delay_minutes,
            "description": description,
        }
    )


def pop_pending_disruption_events(_db: Session) -> list[dict[str, Any]]:
    """Drain queued disruption events (non-blocking)."""
    events = list(_PENDING_QUEUE)
    _PENDING_QUEUE.clear()
    return events
