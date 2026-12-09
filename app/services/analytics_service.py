"""AnalyticsService computing all 10 system KPIs from SQL."""

import json
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.domain import (
    Booking,
    ChangeRequestLog,
    Disruption,
    HealthCheckLog,
    Itinerary,
    Notification,
    RebookingRequest,
)


class AnalyticsService:
    """Computes M1-M4 operational and reliability metrics."""

    def __init__(self, db: Session):
        self.db = db

    def compute_metrics(self) -> dict:
        # 1. booking_accuracy = confirmed bookings whose stored data matches provider snapshot / total confirmed
        confirmed_bookings = list(
            self.db.scalars(select(Booking).where(Booking.booking_status == "CONFIRMED"))
        )
        if confirmed_bookings:
            accurate = 0
            for b in confirmed_bookings:
                if b.provider_confirmed_snapshot:
                    try:
                        snap = json.loads(b.provider_confirmed_snapshot)
                        if snap.get("title") == b.title and abs(float(snap.get("amount", -1)) - float(b.amount)) < 0.01:
                            accurate += 1
                    except json.JSONDecodeError:
                        pass
            booking_accuracy = round((accurate / len(confirmed_bookings)) * 100.0, 2)
        else:
            booking_accuracy = 100.0

        # 2. itinerary_completeness = average completeness_pct across itineraries
        avg_comp = self.db.scalar(select(func.avg(Itinerary.completeness_pct)))
        itinerary_completeness = round(float(avg_comp or 0.0), 2)

        # 3. itinerary_consistency = trips with zero conflicts / total trips
        total_itin = self.db.scalar(select(func.count(Itinerary.itinerary_id))) or 0
        consistent_itin = self.db.scalar(
            select(func.count(Itinerary.itinerary_id)).where(Itinerary.is_consistent.is_(True))
        ) or 0
        itinerary_consistency = round((consistent_itin / total_itin) * 100.0, 2) if total_itin else 100.0

        # 4. successful_change_processing = successful changes / total change requests
        total_changes = self.db.scalar(select(func.count(ChangeRequestLog.change_id))) or 0
        success_changes = self.db.scalar(
            select(func.count(ChangeRequestLog.change_id)).where(ChangeRequestLog.success.is_(True))
        ) or 0
        successful_change_processing = round((success_changes / total_changes) * 100.0, 2) if total_changes else 100.0

        # 5. alert_delivery_rate = delivered notifications / sent notifications
        sent_count = self.db.scalar(
            select(func.count(Notification.notification_id)).where(Notification.sent_at.is_not(None))
        ) or 0
        delivered_count = self.db.scalar(
            select(func.count(Notification.notification_id)).where(Notification.delivery_status == "DELIVERED")
        ) or 0
        alert_delivery_rate = round((delivered_count / sent_count) * 100.0, 2) if sent_count else 100.0

        # 6. notification_latency = avg(sent_at - detected_at) in seconds
        notifs_with_disruption = self.db.execute(
            select(Notification.sent_at, Disruption.detected_at)
            .join(Disruption, Notification.disruption_id == Disruption.disruption_id)
            .where(Notification.sent_at.is_not(None))
        ).all()
        if notifs_with_disruption:
            latencies = [
                max(0.0, (sent_at - detected_at).total_seconds())
                for sent_at, detected_at in notifs_with_disruption
            ]
            notification_latency_sec = round(sum(latencies) / len(latencies), 2)
        else:
            notification_latency_sec = 0.0

        # 7. rebooking_turnaround_time & 8. planning_efficiency
        resolved_rebookings = list(
            self.db.scalars(
                select(RebookingRequest).where(
                    RebookingRequest.rebooking_status == "CONFIRMED",
                    RebookingRequest.resolved_at.is_not(None),
                )
            )
        )
        if resolved_rebookings:
            turnarounds = [
                max(0.0, (r.resolved_at - r.requested_at).total_seconds())
                for r in resolved_rebookings
                if r.resolved_at is not None
            ]
            rebooking_turnaround_time_sec = round(sum(turnarounds) / len(turnarounds), 2)
            planning_efficiency_sec = rebooking_turnaround_time_sec
            planning_efficiency_steps = round(
                sum(r.steps_taken for r in resolved_rebookings) / len(resolved_rebookings), 2
            )
        else:
            rebooking_turnaround_time_sec = 0.0
            planning_efficiency_sec = 0.0
            planning_efficiency_steps = 0.0

        # 9. disruption_recovery_time = avg(resolved_at - detected_at)
        resolved_disruptions = list(
            self.db.scalars(
                select(Disruption).where(
                    Disruption.is_resolved.is_(True),
                    Disruption.resolved_at.is_not(None),
                )
            )
        )
        if resolved_disruptions:
            rec_times = [
                max(0.0, (d.resolved_at - d.detected_at).total_seconds())
                for d in resolved_disruptions
                if d.resolved_at is not None
            ]
            disruption_recovery_time_sec = round(sum(rec_times) / len(rec_times), 2)
        else:
            disruption_recovery_time_sec = 0.0

        # 10. application_uptime = UP heartbeats / total heartbeats
        total_hb = self.db.scalar(select(func.count(HealthCheckLog.check_id))) or 0
        up_hb = self.db.scalar(
            select(func.count(HealthCheckLog.check_id)).where(HealthCheckLog.status == "UP")
        ) or 0
        application_uptime_pct = round((up_hb / total_hb) * 100.0, 2) if total_hb else 100.0

        booking_volume = self.db.scalar(select(func.count(Booking.booking_id))) or 0

        return {
            "booking_accuracy": booking_accuracy,
            "itinerary_completeness": itinerary_completeness,
            "itinerary_consistency": itinerary_consistency,
            "successful_change_processing": successful_change_processing,
            "alert_delivery_rate": alert_delivery_rate,
            "notification_latency_sec": notification_latency_sec,
            "rebooking_turnaround_time_sec": rebooking_turnaround_time_sec,
            "planning_efficiency_sec": planning_efficiency_sec,
            "planning_efficiency_steps": planning_efficiency_steps,
            "disruption_recovery_time_sec": disruption_recovery_time_sec,
            "application_uptime_pct": application_uptime_pct,
            "booking_volume": booking_volume,
        }

    def booking_volume_by_status(self) -> dict[str, int]:
        rows = self.db.execute(
            select(Booking.booking_status, func.count(Booking.booking_id)).group_by(Booking.booking_status)
        ).all()
        return {status: count for status, count in rows}
