"""Data models for Blades in the Dark clocks."""

from dataclasses import dataclass, field
from difflib import get_close_matches
from typing import List, Optional, Tuple


@dataclass
class Clock:
    """Represents a progress clock."""

    name: str
    size: int
    progress: int = 0
    persist: bool = False

    def __post_init__(self):
        assert 1 <= self.size <= 20, "Clock size must be between 1 and 20"
        assert 0 <= self.progress <= self.size, "Progress must be within clock size"

    def tick(self, amount: int = 1) -> None:
        """Advance clock progress."""
        self.progress = min(self.size, self.progress + amount)

    @property
    def is_complete(self) -> bool:
        """Check if clock is filled."""
        return self.progress >= self.size


@dataclass
class UserState:
    """Manages clocks and history for a user."""

    clocks: List[Clock] = field(default_factory=list)
    history: List[Tuple[str, dict]] = field(default_factory=list)

    def add_clock(self, clock: Clock) -> None:
        """Add clock and record in history."""
        self.clocks.append(clock)
        self._record_action("create", {"clock": clock})

    def remove_clock(self, name: str) -> bool:
        """Remove clock by name."""
        for i, clock in enumerate(self.clocks):
            if clock.name == name:
                removed = self.clocks.pop(i)
                self._record_action("remove", {"clock": removed})
                return True
        return False

    def has_clock_exact(self, name: str) -> bool:
        """Check if clock exists using exact name matching."""
        name_normalized = name.lower().strip()
        return any(
            clock.name.lower().strip() == name_normalized for clock in self.clocks
        )

    def find_clock(self, query: str) -> Optional[Clock]:
        """Find clock using fuzzy matching."""
        if not self.clocks:
            return None

        names = [clock.name for clock in self.clocks]
        # Exact match first
        for clock in self.clocks:
            if clock.name.lower() == query.lower():
                return clock

        # Fuzzy match with minimum similarity threshold
        matches = get_close_matches(
            query.lower(), [name.lower() for name in names], n=1, cutoff=0.3
        )
        if matches:
            matched_name = names[[name.lower() for name in names].index(matches[0])]
            return next(clock for clock in self.clocks if clock.name == matched_name)

        # Try substring matching as fallback
        substring_matches = [
            clock for clock in self.clocks if query.lower() in clock.name.lower()
        ]
        if len(substring_matches) == 1:
            return substring_matches[0]

        return None

    def tick_clock(self, query: str, amount: int = 1) -> Optional[Clock]:
        """Tick a clock and record action."""
        clock = self.find_clock(query)
        if clock:
            old_progress = clock.progress
            clock.tick(amount)
            self._record_action(
                "tick",
                {
                    "clock_name": clock.name,
                    "amount": amount,
                    "old_progress": old_progress,
                },
            )
        return clock

    def undo_last_action(self) -> bool:
        """Undo the most recent action."""
        if not self.history:
            return False

        action_type, data = self.history.pop()

        if action_type == "create":
            # Remove the last added clock
            self.clocks = [c for c in self.clocks if c.name != data["clock"].name]
        elif action_type == "tick":
            clock = self.find_clock(data["clock_name"])
            if clock:
                clock.progress = data["old_progress"]
        elif action_type == "remove":
            self.clocks.append(data["clock"])

        return True

    def clear_non_persistent(self) -> int:
        """Remove all non-persistent clocks."""
        count = len([c for c in self.clocks if not c.persist])
        self.clocks = [c for c in self.clocks if c.persist]
        return count

    def _record_action(self, action_type: str, data: dict) -> None:
        """Record action for undo functionality."""
        self.history.append((action_type, data))
        # Keep only last 10 actions to prevent memory bloat
        if len(self.history) > 10:
            self.history.pop(0)
