"""Unit tests for Booking, Trip, and RebookingRequest state machines."""

import pytest

from app.models.exceptions import InvalidTransitionError
from app.models.state_machines import (
    BookingStateMachine,
    BookingStatus,
    RebookingStateMachine,
    RebookingStatus,
    TripStateMachine,
    TripStatus,
)


def test_valid_booking_transitions():
    assert BookingStateMachine.transition("DRAFT", "PENDING") == "PENDING"
    assert BookingStateMachine.transition("PENDING", "CONFIRMED") == "CONFIRMED"
    assert BookingStateMachine.transition("PENDING", "FAILED") == "FAILED"
    assert BookingStateMachine.transition("CONFIRMED", "MODIFIED") == "MODIFIED"
    assert BookingStateMachine.transition("MODIFIED", "CONFIRMED") == "CONFIRMED"
    assert BookingStateMachine.transition("CONFIRMED", "CANCELLED") == "CANCELLED"
    assert BookingStateMachine.transition("CONFIRMED", "DISRUPTED") == "DISRUPTED"
    assert BookingStateMachine.transition("DISRUPTED", "REBOOKED") == "REBOOKED"
    assert BookingStateMachine.transition("DISRUPTED", "CANCELLED") == "CANCELLED"
    assert BookingStateMachine.transition("CONFIRMED", "COMPLETED") == "COMPLETED"


@pytest.mark.parametrize(
    "src,dst",
    [
        ("DRAFT", "CONFIRMED"),
        ("DRAFT", "CANCELLED"),
        ("PENDING", "DISRUPTED"),
        ("COMPLETED", "CANCELLED"),
        ("COMPLETED", "CONFIRMED"),
        ("CANCELLED", "CONFIRMED"),
        ("REBOOKED", "CONFIRMED"),
        ("FAILED", "PENDING"),
        ("DISRUPTED", "CONFIRMED"),
    ],
)
def test_invalid_booking_transitions_raise(src: str, dst: str):
    with pytest.raises(InvalidTransitionError):
        BookingStateMachine.transition(src, dst)


def test_trip_state_machine():
    assert TripStateMachine.transition(TripStatus.PLANNED.value, TripStatus.ACTIVE.value) == "ACTIVE"
    assert TripStateMachine.transition(TripStatus.ACTIVE.value, TripStatus.COMPLETED.value) == "COMPLETED"
    assert TripStateMachine.transition(TripStatus.PLANNED.value, TripStatus.CANCELLED.value) == "CANCELLED"
    with pytest.raises(InvalidTransitionError):
        TripStateMachine.transition(TripStatus.COMPLETED.value, TripStatus.ACTIVE.value)


def test_rebooking_state_machine():
    s = RebookingStatus.REQUESTED.value
    s = RebookingStateMachine.transition(s, RebookingStatus.OPTIONS_OFFERED.value)
    s = RebookingStateMachine.transition(s, RebookingStatus.ACCEPTED.value)
    s = RebookingStateMachine.transition(s, RebookingStatus.CONFIRMED.value)
    assert s == "CONFIRMED"
    with pytest.raises(InvalidTransitionError):
        RebookingStateMachine.transition(RebookingStatus.CONFIRMED.value, RebookingStatus.REQUESTED.value)
