"""Abstract ProviderAdapter interface (Adapter pattern)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class AlternativeOption:
    """Standardized alternative option returned by any ProviderAdapter."""

    option_id: str
    provider_name: str
    title: str
    start_time: datetime
    end_time: datetime
    price: float
    duration_minutes: int
    time_diff_minutes: int
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "option_id": self.option_id,
            "provider_name": self.provider_name,
            "title": self.title,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "price": self.price,
            "duration_minutes": self.duration_minutes,
            "time_diff_minutes": self.time_diff_minutes,
            "details": self.details,
        }


@dataclass
class ProviderBookingResult:
    """Result of a booking or cancellation call to an external provider."""

    success: bool
    provider_name: str
    provider_reference: str
    status: str
    confirmed_snapshot: dict[str, Any] = field(default_factory=dict)
    message: str = ""


class ProviderAdapter(ABC):
    """Abstract base class for external travel service providers."""

    provider_name: str = "BASE"

    @abstractmethod
    def search_alternatives(
        self,
        booking_type: str,
        location: str,
        original_start: datetime,
        original_end: datetime,
        original_amount: float,
        delay_minutes: int = 0,
    ) -> list[AlternativeOption]:
        """Search for alternative rebooking options."""

    @abstractmethod
    def book(self, payload: dict[str, Any]) -> ProviderBookingResult:
        """Create a reservation with the external provider."""

    @abstractmethod
    def cancel(self, provider_reference: str) -> ProviderBookingResult:
        """Cancel an existing reservation with the external provider."""

    @abstractmethod
    def get_status(self, provider_reference: str) -> dict[str, Any]:
        """Fetch live booking status from the external provider."""
