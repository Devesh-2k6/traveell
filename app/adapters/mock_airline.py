"""Mock Airline Provider Adapter."""

import uuid
from datetime import datetime, timedelta
from typing import Any

from app.adapters.base import AlternativeOption, ProviderAdapter, ProviderBookingResult


class MockAirlineAdapter(ProviderAdapter):
    """Simulates an airline GDS/NDC booking API."""

    provider_name = "SkyLink GDS"

    def search_alternatives(
        self,
        booking_type: str,
        location: str,
        original_start: datetime,
        original_end: datetime,
        original_amount: float,
        delay_minutes: int = 0,
    ) -> list[AlternativeOption]:
        base_duration = max(60, int((original_end - original_start).total_seconds() // 60))
        shift = timedelta(minutes=max(60, delay_minutes))
        candidates = [
            ("OPT-FLT-1", "Express Air EX204 (Direct)", original_start + timedelta(minutes=90), base_duration - 15, round(original_amount * 1.15, 2)),
            ("OPT-FLT-2", "BudgetJet BJ118 (1 Stop)", original_start + shift + timedelta(hours=1), base_duration + 75, round(original_amount * 0.85, 2)),
            ("OPT-FLT-3", "GlobalWings GW512 (Direct)", original_start + timedelta(hours=2), base_duration, round(original_amount * 1.02, 2)),
        ]
        options: list[AlternativeOption] = []
        for opt_id, title, start_dt, dur_min, price in candidates:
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
                    details={"flight_number": title.split()[1], "seat_class": "ECONOMY"},
                )
            )
        return options

    def book(self, payload: dict[str, Any]) -> ProviderBookingResult:
        ref = f"AIR-{uuid.uuid4().hex[:8].upper()}"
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
            message="Flight confirmed via SkyLink GDS",
        )

    def cancel(self, provider_reference: str) -> ProviderBookingResult:
        return ProviderBookingResult(
            success=True,
            provider_name=self.provider_name,
            provider_reference=provider_reference,
            status="CANCELLED",
            message=f"Airline reservation {provider_reference} cancelled",
        )

    def get_status(self, provider_reference: str) -> dict[str, Any]:
        return {"provider_reference": provider_reference, "status": "CONFIRMED", "provider": self.provider_name}
