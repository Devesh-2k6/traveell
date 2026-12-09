"""Mock Hotel Provider Adapter."""

import uuid
from datetime import datetime, timedelta
from typing import Any

from app.adapters.base import AlternativeOption, ProviderAdapter, ProviderBookingResult


class MockHotelAdapter(ProviderAdapter):
    """Simulates a hotel aggregator API."""

    provider_name = "StayConnect Hub"

    def search_alternatives(
        self,
        booking_type: str,
        location: str,
        original_start: datetime,
        original_end: datetime,
        original_amount: float,
        delay_minutes: int = 0,
    ) -> list[AlternativeOption]:
        dur_min = max(720, int((original_end - original_start).total_seconds() // 60))
        shift = timedelta(minutes=delay_minutes)
        candidates = [
            ("OPT-HTL-1", f"Grand Central {location} (Deluxe)", original_start + shift, round(original_amount * 1.10, 2)),
            ("OPT-HTL-2", f"CityInn Express {location} (Standard)", original_start + shift + timedelta(hours=1), round(original_amount * 0.80, 2)),
            ("OPT-HTL-3", f"Harborview Suites {location} (Suite)", original_start + timedelta(minutes=30), round(original_amount * 1.25, 2)),
        ]
        options: list[AlternativeOption] = []
        for opt_id, title, start_dt, price in candidates:
            end_dt = original_end + shift if delay_minutes > 0 else original_end
            if end_dt <= start_dt:
                end_dt = start_dt + timedelta(minutes=dur_min)
            diff = abs(int((start_dt - original_start).total_seconds() // 60))
            options.append(
                AlternativeOption(
                    option_id=opt_id,
                    provider_name=self.provider_name,
                    title=title,
                    start_time=start_dt,
                    end_time=end_dt,
                    price=price,
                    duration_minutes=int((end_dt - start_dt).total_seconds() // 60),
                    time_diff_minutes=diff,
                    details={"hotel_name": title.split(" (")[0], "room_type": "DELUXE"},
                )
            )
        return options

    def book(self, payload: dict[str, Any]) -> ProviderBookingResult:
        ref = f"HTL-{uuid.uuid4().hex[:8].upper()}"
        return ProviderBookingResult(
            success=True,
            provider_name=self.provider_name,
            provider_reference=ref,
            status="CONFIRMED",
            confirmed_snapshot={
                "title": payload.get("title"),
                "start_time": str(payload.get("start_time")),
                "end_time": str(payload.get("end_time")),
                "amount": float(payload.get("amount", 0)),
            },
            message="Hotel reservation confirmed via StayConnect Hub",
        )

    def cancel(self, provider_reference: str) -> ProviderBookingResult:
        return ProviderBookingResult(
            success=True,
            provider_name=self.provider_name,
            provider_reference=provider_reference,
            status="CANCELLED",
            message=f"Hotel reservation {provider_reference} cancelled",
        )

    def get_status(self, provider_reference: str) -> dict[str, Any]:
        return {"provider_reference": provider_reference, "status": "CONFIRMED", "provider": self.provider_name}
