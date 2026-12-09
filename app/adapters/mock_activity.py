"""Mock Activity Provider Adapter."""

import uuid
from datetime import datetime, timedelta
from typing import Any

from app.adapters.base import AlternativeOption, ProviderAdapter, ProviderBookingResult


class MockActivityAdapter(ProviderAdapter):
    """Simulates a local tours and activities provider API."""

    provider_name = "LocalPass Experiences"

    def search_alternatives(
        self,
        booking_type: str,
        location: str,
        original_start: datetime,
        original_end: datetime,
        original_amount: float,
        delay_minutes: int = 0,
    ) -> list[AlternativeOption]:
        dur_min = max(60, int((original_end - original_start).total_seconds() // 60))
        shift = timedelta(minutes=max(60, delay_minutes))
        candidates = [
            ("OPT-ACT-1", f"Afternoon Guided Tour - {location}", original_start + shift, round(original_amount * 0.90, 2)),
            ("OPT-ACT-2", f"VIP Skip-the-Line - {location}", original_start + timedelta(hours=3), round(original_amount * 1.20, 2)),
            ("OPT-ACT-3", f"Evening Cultural Walk - {location}", original_start + timedelta(hours=5), round(original_amount * 0.75, 2)),
        ]
        options: list[AlternativeOption] = []
        for opt_id, title, start_dt, price in candidates:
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
                    duration_minutes=dur_min,
                    time_diff_minutes=diff,
                    details={"activity_name": title, "venue": location},
                )
            )
        return options

    def book(self, payload: dict[str, Any]) -> ProviderBookingResult:
        ref = f"ACT-{uuid.uuid4().hex[:8].upper()}"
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
            message="Activity confirmed via LocalPass Experiences",
        )

    def cancel(self, provider_reference: str) -> ProviderBookingResult:
        return ProviderBookingResult(
            success=True,
            provider_name=self.provider_name,
            provider_reference=provider_reference,
            status="CANCELLED",
            message=f"Activity reservation {provider_reference} cancelled",
        )

    def get_status(self, provider_reference: str) -> dict[str, Any]:
        return {"provider_reference": provider_reference, "status": "CONFIRMED", "provider": self.provider_name}
