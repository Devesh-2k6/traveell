"""Strategy Pattern for ranking alternative rebooking options."""

from abc import ABC, abstractmethod

from app.adapters.base import AlternativeOption


class RebookingStrategy(ABC):
    """Abstract strategy for ranking rebooking alternatives."""

    name: str = "BASE"

    @abstractmethod
    def rank(self, options: list[AlternativeOption]) -> list[AlternativeOption]:
        """Return options ordered from best to worst according to strategy."""


class CheapestStrategy(RebookingStrategy):
    """Ranks alternatives by lowest price first."""

    name = "CHEAPEST"

    def rank(self, options: list[AlternativeOption]) -> list[AlternativeOption]:
        return sorted(options, key=lambda o: (o.price, o.time_diff_minutes))


class FastestStrategy(RebookingStrategy):
    """Ranks alternatives by shortest travel duration first."""

    name = "FASTEST"

    def rank(self, options: list[AlternativeOption]) -> list[AlternativeOption]:
        return sorted(options, key=lambda o: (o.duration_minutes, o.price))


class ClosestToOriginalTimeStrategy(RebookingStrategy):
    """Ranks alternatives by smallest deviation from original departure/start time."""

    name = "CLOSEST_TIME"

    def rank(self, options: list[AlternativeOption]) -> list[AlternativeOption]:
        return sorted(options, key=lambda o: (o.time_diff_minutes, o.price))


def get_rebooking_strategy(strategy_name: str) -> RebookingStrategy:
    """Factory helper returning the requested RebookingStrategy."""
    mapping: dict[str, RebookingStrategy] = {
        "CHEAPEST": CheapestStrategy(),
        "FASTEST": FastestStrategy(),
        "CLOSEST_TIME": ClosestToOriginalTimeStrategy(),
    }
    key = (strategy_name or "CHEAPEST").upper()
    return mapping.get(key, CheapestStrategy())
