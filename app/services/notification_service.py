"""Observer Pattern: NotificationService & ItineraryCheckerObserver with real/simulated gateways."""

import logging
import random
import smtplib
from abc import ABC, abstractmethod
from datetime import timedelta
from email.message import EmailMessage

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.domain import Disruption, Notification, Trip, utcnow
from app.repositories.repos import NotificationRepository, TravellerRepository, TripRepository
from app.services.validator import ItineraryValidator

logger = logging.getLogger(__name__)


class DisruptionObserver(ABC):
    """Abstract observer notified whenever a Disruption is detected."""

    @abstractmethod
    def update(self, disruption: Disruption, affected_booking_ids: list[int]) -> None:
        """React to a newly detected Disruption."""


class ChannelGateway(ABC):
    """Abstract gateway for delivering notifications over a channel."""

    @abstractmethod
    def send(self, recipient: str, subject: str, message: str) -> bool:
        """Deliver message to recipient; return True if delivered."""


class SimulatedGateway(ChannelGateway):
    """Simulates delivery with configurable failure rate."""

    def __init__(self, failure_rate: float = 0.05):
        self.failure_rate = failure_rate

    def send(self, recipient: str, subject: str, message: str) -> bool:
        return random.random() >= self.failure_rate


class TwilioSmsGateway(ChannelGateway):
    """Sends real SMS via Twilio REST API to the traveller's registered phone."""

    def __init__(self, account_sid: str, auth_token: str, from_number: str):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number

    def send(self, recipient: str, subject: str, message: str) -> bool:
        if not recipient or not self.account_sid or not self.auth_token or not self.from_number:
            logger.warning("Twilio SMS skipped: missing recipient phone or Twilio credentials")
            return False
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        try:
            resp = httpx.post(
                url,
                data={"From": self.from_number, "To": recipient, "Body": f"{subject}: {message}"},
                auth=(self.account_sid, self.auth_token),
                timeout=10.0,
            )
            if resp.status_code in (200, 201):
                logger.info("Twilio SMS delivered to %s", recipient)
                return True
            logger.error("Twilio SMS failed (%s): %s", resp.status_code, resp.text)
            return False
        except Exception as exc:
            logger.error("Twilio SMS exception for %s: %s", recipient, exc)
            return False


class SmtpEmailGateway(ChannelGateway):
    """Sends real email via SMTP to the traveller's registered email."""

    def __init__(self, host: str, port: int, user: str, password: str, from_email: str):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.from_email = from_email

    def send(self, recipient: str, subject: str, message: str) -> bool:
        if not recipient or not self.host or not self.from_email:
            logger.warning("SMTP Email skipped: missing recipient email or SMTP config")
            return False
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = self.from_email
            msg["To"] = recipient
            msg.set_content(message)
            with smtplib.SMTP(self.host, self.port, timeout=10) as server:
                server.starttls()
                if self.user and self.password:
                    server.login(self.user, self.password)
                server.send_message(msg)
            logger.info("SMTP Email delivered to %s", recipient)
            return True
        except Exception as exc:
            logger.error("SMTP Email exception for %s: %s", recipient, exc)
            return False


class NotificationService(DisruptionObserver):
    """Concrete Observer emitting IN_APP, EMAIL, and SMS notifications."""

    CHANNELS = ("IN_APP", "EMAIL", "SMS")

    def __init__(self, db: Session, failure_rate: float | None = None):
        self.db = db
        self.repo = NotificationRepository(db)
        settings = get_settings()
        self.failure_rate = settings.NOTIFICATION_FAILURE_RATE if failure_rate is None else failure_rate

        self.sms_gateway: ChannelGateway = (
            TwilioSmsGateway(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_FROM_NUMBER)
            if settings.SMS_GATEWAY.lower() == "twilio"
            else SimulatedGateway(self.failure_rate)
        )
        self.email_gateway: ChannelGateway = (
            SmtpEmailGateway(
                settings.SMTP_HOST,
                settings.SMTP_PORT,
                settings.SMTP_USER,
                settings.SMTP_PASSWORD,
                settings.SMTP_FROM_EMAIL,
            )
            if settings.EMAIL_GATEWAY.lower() == "smtp"
            else SimulatedGateway(self.failure_rate)
        )

    def update(self, disruption: Disruption, affected_booking_ids: list[int]) -> None:
        trip = TripRepository(self.db).get_by_id(disruption.trip_id)
        if not trip:
            return
        traveller = TravellerRepository(self.db).get_by_id(trip.traveller_id)
        subject = f"[{disruption.severity}] {disruption.disruption_type} on Trip '{trip.title}'"
        message = (
            f"{disruption.description}. Delay: {disruption.delay_minutes} mins. "
            f"Affected booking IDs: {affected_booking_ids}. Open Disruption #{disruption.disruption_id} to rebook."
        )
        self.dispatch_multi_channel(
            traveller_id=trip.traveller_id,
            disruption_id=disruption.disruption_id,
            subject=subject,
            message=message,
            recipient_email=traveller.email if traveller else None,
            recipient_phone=traveller.phone if traveller else None,
        )

    def dispatch_multi_channel(
        self,
        traveller_id: int,
        disruption_id: int | None,
        subject: str,
        message: str,
        recipient_email: str | None = None,
        recipient_phone: str | None = None,
    ) -> list[Notification]:
        created: list[Notification] = []
        now = utcnow()
        for channel in self.CHANNELS:
            sent_at = now
            if channel == "IN_APP":
                delivered = True
            elif channel == "EMAIL":
                delivered = self.email_gateway.send(recipient_email or "", subject, message)
            else:
                delivered = self.sms_gateway.send(recipient_phone or "", subject, message)

            delivered_at = now + timedelta(milliseconds=random.randint(150, 950)) if delivered else None
            status = "DELIVERED" if delivered else "FAILED"
            notif = Notification(
                traveller_id=traveller_id,
                disruption_id=disruption_id,
                channel=channel,
                subject=subject,
                message=message,
                delivery_status=status,
                is_read=False,
                created_at=now,
                sent_at=sent_at,
                delivered_at=delivered_at,
            )
            self.repo.save(notif)
            created.append(notif)
        self.db.flush()
        return created


class ItineraryCheckerObserver(DisruptionObserver):
    """Concrete Observer that re-validates the Trip itinerary upon disruption."""

    def __init__(self, db: Session):
        self.db = db
        self.validator = ItineraryValidator(db)

    def update(self, disruption: Disruption, affected_booking_ids: list[int]) -> None:
        trip: Trip | None = TripRepository(self.db).get_by_id(disruption.trip_id)
        if trip:
            self.validator.validate_trip(trip, persist=True)
