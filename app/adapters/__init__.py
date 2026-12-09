"""Configuration-driven ProviderRegistry for swappable adapters."""

from app.adapters.base import ProviderAdapter
from app.adapters.mock_activity import MockActivityAdapter
from app.adapters.mock_airline import MockAirlineAdapter
from app.adapters.mock_hotel import MockHotelAdapter
from app.config import get_settings


class ProviderRegistry:
    """Resolves the configured ProviderAdapter for a booking type."""

    _AIRLINE_PROVIDERS: dict[str, type[ProviderAdapter]] = {
        "mock_airline": MockAirlineAdapter,
    }
    _HOTEL_PROVIDERS: dict[str, type[ProviderAdapter]] = {
        "mock_hotel": MockHotelAdapter,
    }
    _ACTIVITY_PROVIDERS: dict[str, type[ProviderAdapter]] = {
        "mock_activity": MockActivityAdapter,
    }

    @classmethod
    def get_adapter(cls, booking_type: str) -> ProviderAdapter:
        settings = get_settings()
        btype = booking_type.upper()
        if btype == "FLIGHT":
            adapter_cls = cls._AIRLINE_PROVIDERS.get(settings.AIRLINE_PROVIDER, MockAirlineAdapter)
            return adapter_cls()
        if btype == "HOTEL":
            adapter_cls = cls._HOTEL_PROVIDERS.get(settings.HOTEL_PROVIDER, MockHotelAdapter)
            return adapter_cls()
        if btype == "ACTIVITY":
            adapter_cls = cls._ACTIVITY_PROVIDERS.get(settings.ACTIVITY_PROVIDER, MockActivityAdapter)
            return adapter_cls()
        raise ValueError(f"Unsupported booking_type for adapter: {booking_type}")
