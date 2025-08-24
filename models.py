"""Data models for Blades in the Dark clocks."""

from dataclasses import dataclass, field
from difflib import get_close_matches
from typing import List, Optional, Tuple

GLOBAL_CLOCK_COUNTER = 0


@dataclass
class Clock:
    """Represents a progress clock."""

    name: str
    size: int
    progress: int = 0
    persist: bool = False
    color_seed: Optional[int] = None  # For consistent coloring

    def __post_init__(self):
        assert 1 <= self.size <= 20, "Clock size must be between 1 and 20"
        assert 0 <= self.progress <= self.size, "Progress must be within clock size"

        # Generate color seed based on name if not provided
        if self.color_seed is None:
            global GLOBAL_CLOCK_COUNTER
            self.color_seed = GLOBAL_CLOCK_COUNTER
            GLOBAL_CLOCK_COUNTER += 1
            # self.color_seed = hash(self.name) % 1000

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
            if clock.name.lower().strip() == name.lower().strip():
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

        query = query.lower().strip()

        # Exact match first (case insensitive)
        for clock in self.clocks:
            if clock.name.lower() == query:
                return clock

        # Substring match (more restrictive)
        substring_matches = [
            clock for clock in self.clocks if query in clock.name.lower()
        ]
        if len(substring_matches) == 1:
            return substring_matches[0]

        # Fuzzy match with higher threshold (0.6 instead of 0.3)
        names = [clock.name for clock in self.clocks]
        matches = get_close_matches(
            query, [name.lower() for name in names], n=1, cutoff=0.6
        )
        if matches:
            matched_name = names[[name.lower() for name in names].index(matches[0])]
            return next(clock for clock in self.clocks if clock.name == matched_name)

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
        elif action_type == "clear_all":
            # Restore all removed clocks
            self.clocks.extend(data["removed_clocks"])

        return True

    def clear_non_persistent(self) -> Tuple[int, List[Clock]]:
        """Remove all non-persistent clocks and return count and removed clocks."""
        removed = [c for c in self.clocks if not c.persist]
        self.clocks = [c for c in self.clocks if c.persist]
        if removed:
            self._record_action("clear_all", {"removed_clocks": removed})
        return len(removed), removed

    def _record_action(self, action_type: str, data: dict) -> None:
        """Record action for undo functionality."""
        self.history.append((action_type, data))
        # Keep only last 10 actions to prevent memory bloat
        if len(self.history) > 10:
            self.history.pop(0)
