"""State Pattern implementations for Booking, Trip, and RebookingRequest lifecycles."""

from abc import ABC
from enum import Enum

from app.models.exceptions import InvalidTransitionError


class BookingStatus(str, Enum):
    DRAFT = "DRAFT"
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    MODIFIED = "MODIFIED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    DISRUPTED = "DISRUPTED"
    REBOOKED = "REBOOKED"
    COMPLETED = "COMPLETED"


class TripStatus(str, Enum):
    PLANNED = "PLANNED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class RebookingStatus(str, Enum):
    REQUESTED = "REQUESTED"
    OPTIONS_OFFERED = "OPTIONS_OFFERED"
    ACCEPTED = "ACCEPTED"
    CONFIRMED = "CONFIRMED"
    FAILED = "FAILED"


class State(ABC):
    """Abstract State base class defining allowed transitions."""

    name: str
    allowed_transitions: frozenset[str] = frozenset()
    is_terminal: bool = False

    @classmethod
    def can_transition_to(cls, target: str) -> bool:
        return target in cls.allowed_transitions

    @classmethod
    def validate_transition(cls, entity_name: str, target: str) -> None:
        if not cls.can_transition_to(target):
            raise InvalidTransitionError(entity_name, cls.name, target)


# --- Booking State Classes ---
class DraftState(State):
    name = BookingStatus.DRAFT.value
    allowed_transitions = frozenset({BookingStatus.PENDING.value})


class PendingState(State):
    name = BookingStatus.PENDING.value
    allowed_transitions = frozenset({BookingStatus.CONFIRMED.value, BookingStatus.FAILED.value})


class ConfirmedState(State):
    name = BookingStatus.CONFIRMED.value
    allowed_transitions = frozenset({
        BookingStatus.MODIFIED.value,
        BookingStatus.CANCELLED.value,
        BookingStatus.DISRUPTED.value,
        BookingStatus.COMPLETED.value,
    })


class ModifiedState(State):
    name = BookingStatus.MODIFIED.value
    allowed_transitions = frozenset({BookingStatus.CONFIRMED.value})


class DisruptedState(State):
    name = BookingStatus.DISRUPTED.value
    allowed_transitions = frozenset({BookingStatus.REBOOKED.value, BookingStatus.CANCELLED.value})


class FailedState(State):
    name = BookingStatus.FAILED.value
    allowed_transitions = frozenset()
    is_terminal = True


class RebookedState(State):
    name = BookingStatus.REBOOKED.value
    allowed_transitions = frozenset()
    is_terminal = True


class CancelledState(State):
    name = BookingStatus.CANCELLED.value
    allowed_transitions = frozenset()
    is_terminal = True


class CompletedState(State):
    name = BookingStatus.COMPLETED.value
    allowed_transitions = frozenset()
    is_terminal = True


class BookingStateMachine:
    """State registry and validator for Booking lifecycle."""

    _states: dict[str, type[State]] = {
        BookingStatus.DRAFT.value: DraftState,
        BookingStatus.PENDING.value: PendingState,
        BookingStatus.CONFIRMED.value: ConfirmedState,
        BookingStatus.MODIFIED.value: ModifiedState,
        BookingStatus.FAILED.value: FailedState,
        BookingStatus.CANCELLED.value: CancelledState,
        BookingStatus.DISRUPTED.value: DisruptedState,
        BookingStatus.REBOOKED.value: RebookedState,
        BookingStatus.COMPLETED.value: CompletedState,
    }

    @classmethod
    def get_state(cls, status: str) -> type[State]:
        if status not in cls._states:
            raise ValueError(f"Unknown booking status: {status}")
        return cls._states[status]

    @classmethod
    def transition(cls, current_status: str, target_status: str) -> str:
        state_cls = cls.get_state(current_status)
        state_cls.validate_transition("Booking", target_status)
        return target_status


# --- Trip State Classes ---
class TripPlannedState(State):
    name = TripStatus.PLANNED.value
    allowed_transitions = frozenset({TripStatus.ACTIVE.value, TripStatus.CANCELLED.value})


class TripActiveState(State):
    name = TripStatus.ACTIVE.value
    allowed_transitions = frozenset({TripStatus.COMPLETED.value, TripStatus.CANCELLED.value})


class TripCompletedState(State):
    name = TripStatus.COMPLETED.value
    allowed_transitions = frozenset()
    is_terminal = True


class TripCancelledState(State):
    name = TripStatus.CANCELLED.value
    allowed_transitions = frozenset()
    is_terminal = True


class TripStateMachine:
    """State registry and validator for Trip lifecycle."""

    _states: dict[str, type[State]] = {
        TripStatus.PLANNED.value: TripPlannedState,
        TripStatus.ACTIVE.value: TripActiveState,
        TripStatus.COMPLETED.value: TripCompletedState,
        TripStatus.CANCELLED.value: TripCancelledState,
    }

    @classmethod
    def transition(cls, current_status: str, target_status: str) -> str:
        if current_status not in cls._states:
            raise ValueError(f"Unknown trip status: {current_status}")
        cls._states[current_status].validate_transition("Trip", target_status)
        return target_status


# --- RebookingRequest State Classes ---
class RebookingRequestedState(State):
    name = RebookingStatus.REQUESTED.value
    allowed_transitions = frozenset({RebookingStatus.OPTIONS_OFFERED.value, RebookingStatus.FAILED.value})


class RebookingOptionsOfferedState(State):
    name = RebookingStatus.OPTIONS_OFFERED.value
    allowed_transitions = frozenset({RebookingStatus.ACCEPTED.value, RebookingStatus.FAILED.value})


class RebookingAcceptedState(State):
    name = RebookingStatus.ACCEPTED.value
    allowed_transitions = frozenset({RebookingStatus.CONFIRMED.value, RebookingStatus.FAILED.value})


class RebookingConfirmedState(State):
    name = RebookingStatus.CONFIRMED.value
    allowed_transitions = frozenset()
    is_terminal = True


class RebookingFailedState(State):
    name = RebookingStatus.FAILED.value
    allowed_transitions = frozenset()
    is_terminal = True


class RebookingStateMachine:
    """State registry and validator for RebookingRequest lifecycle."""

    _states: dict[str, type[State]] = {
        RebookingStatus.REQUESTED.value: RebookingRequestedState,
        RebookingStatus.OPTIONS_OFFERED.value: RebookingOptionsOfferedState,
        RebookingStatus.ACCEPTED.value: RebookingAcceptedState,
        RebookingStatus.CONFIRMED.value: RebookingConfirmedState,
        RebookingStatus.FAILED.value: RebookingFailedState,
    }

    @classmethod
    def transition(cls, current_status: str, target_status: str) -> str:
        if current_status not in cls._states:
            raise ValueError(f"Unknown rebooking status: {current_status}")
        cls._states[current_status].validate_transition("RebookingRequest", target_status)
        return target_status
