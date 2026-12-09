"""APScheduler background jobs for disruption polling, heartbeat uptime, and deadline reminders."""

import logging
import time
from datetime import timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from app.config import get_settings
from app.database import SessionLocal
from app.models.domain import Booking, HealthCheckLog, Notification, utcnow
from app.models.state_machines import BookingStatus
from app.services.disruption_service import DisruptionMonitor
from simulation.disruption_feed import pop_pending_disruption_events

logger = logging.getLogger(__name__)
scheduler = BackgroundScheduler()


def poll_disruptions_job() -> None:
    """Poll mock provider disruption feed every 30s and trigger DisruptionMonitor."""
    db = SessionLocal()
    try:
        events = pop_pending_disruption_events(db)
        if not events:
            return
        monitor = DisruptionMonitor(db)
        for ev in events:
            try:
                monitor.record_disruption(
                    trip_id=ev["trip_id"],
                    booking_id=ev["booking_id"],
                    disruption_type=ev["disruption_type"],
                    delay_minutes=ev.get("delay_minutes", 0),
                    description=ev.get("description"),
                    source="POLL_FEED",
                )
            except Exception as exc:
                logger.warning("Skipping feed event %s: %s", ev, exc)
    finally:
        db.close()


def heartbeat_job() -> None:
    """Record application heartbeat in health_check_log for uptime calculation."""
    start = time.perf_counter()
    db = SessionLocal()
    try:
        db.execute(select(1))
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        db.add(HealthCheckLog(status="UP", response_time_ms=elapsed_ms, checked_at=utcnow()))
        db.commit()
    except Exception as exc:
        logger.error("Heartbeat check failed: %s", exc)
        db.rollback()
        db.add(HealthCheckLog(status="DOWN", response_time_ms=0.0, checked_at=utcnow()))
        db.commit()
    finally:
        db.close()


def deadline_reminder_job() -> None:
    """Send in-app reminder for confirmed bookings whose cancellation_deadline is within 24 hours."""
    db = SessionLocal()
    try:
        now = utcnow()
        window_end = now + timedelta(hours=24)
        upcoming = list(
            db.scalars(
                select(Booking).where(
                    Booking.booking_status == BookingStatus.CONFIRMED.value,
                    Booking.cancellation_deadline >= now,
                    Booking.cancellation_deadline <= window_end,
                )
            )
        )
        for b in upcoming:
            subject = f"Cancellation deadline approaching for {b.title}"
            existing = db.scalar(
                select(Notification).where(
                    Notification.traveller_id == b.traveller_id,
                    Notification.subject == subject,
                )
            )
            if not existing:
                db.add(
                    Notification(
                        traveller_id=b.traveller_id,
                        channel="IN_APP",
                        subject=subject,
                        message=f"Free cancellation for Booking #{b.booking_id} ({b.title}) ends at {b.cancellation_deadline:%Y-%m-%d %H:%M}.",
                        delivery_status="DELIVERED",
                        sent_at=now,
                        delivered_at=now,
                    )
                )
        db.commit()
    finally:
        db.close()


def start_scheduler() -> None:
    """Start APScheduler if not already running."""
    if scheduler.running:
        return
    settings = get_settings()
    scheduler.add_job(
        poll_disruptions_job,
        "interval",
        seconds=settings.DISRUPTION_POLL_INTERVAL_SECONDS,
        id="poll_disruptions",
        replace_existing=True,
    )
    scheduler.add_job(
        heartbeat_job,
        "interval",
        seconds=settings.HEARTBEAT_INTERVAL_SECONDS,
        id="heartbeat",
        replace_existing=True,
    )
    scheduler.add_job(
        deadline_reminder_job,
        "interval",
        seconds=60,
        id="deadline_reminders",
        replace_existing=True,
    )
    scheduler.start()
    heartbeat_job()
    logger.info("APScheduler started (poll=%ss, heartbeat=%ss)", settings.DISRUPTION_POLL_INTERVAL_SECONDS, settings.HEARTBEAT_INTERVAL_SECONDS)


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
