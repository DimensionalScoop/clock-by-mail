"""Comprehensive test suite for Blades in the Dark clock bot."""

import os
import pytest
from pathlib import Path

from models import Clock, UserState
from renderer import ClockRenderer


class TestClock:
    """Test Clock model."""

    def test_clock_creation(self):
        clock = Clock("Test Clock", 6)
        assert clock.name == "Test Clock"
        assert clock.size == 6
        assert clock.progress == 0
        assert not clock.persist
        assert not clock.is_complete

    def test_clock_with_persist(self):
        clock = Clock("Persistent", 4, persist=True)
        assert clock.persist

    def test_clock_validation(self):
        with pytest.raises(AssertionError):
            Clock("Invalid", 0)  # Size too small

        with pytest.raises(AssertionError):
            Clock("Invalid", 25)  # Size too large

        with pytest.raises(AssertionError):
            Clock("Invalid", 4, progress=-1)  # Negative progress

        with pytest.raises(AssertionError):
            Clock("Invalid", 4, progress=6)  # Progress exceeds size

    def test_tick_progress(self):
        clock = Clock("Ticking", 6)
        clock.tick()
        assert clock.progress == 1

        clock.tick(3)
        assert clock.progress == 4
        assert not clock.is_complete

        clock.tick(10)  # Should cap at size
        assert clock.progress == 6
        assert clock.is_complete

    def test_completion_status(self):
        clock = Clock("Complete Test", 3, progress=3)
        assert clock.is_complete

        clock.progress = 2
        assert not clock.is_complete


class TestUserState:
    """Test UserState management."""

    def test_add_clock(self):
        state = UserState()
        clock = Clock("Test", 4)

        state.add_clock(clock)
        assert len(state.clocks) == 1
        assert len(state.history) == 1
        assert state.history[0][0] == "create"

    def test_exact_name_matching(self):
        state = UserState()
        state.add_clock(Clock("Room Fire", 6))

        # Exact matches
        assert state.has_clock_exact("Room Fire") is True
        assert state.has_clock_exact("room fire") is True  # Case insensitive
        assert state.has_clock_exact(" Room Fire ") is True  # Stripped

        # Non-exact matches should fail
        assert state.has_clock_exact("Fire") is False
        assert state.has_clock_exact("Room") is False
        state = UserState()
        clock = Clock("Room Fire", 6)
        state.add_clock(clock)

        found = state.find_clock("Room Fire")
        assert found is not None
        assert found.name == "Room Fire"

        # Case insensitive
        found = state.find_clock("room fire")
        assert found is not None

    def test_find_clock_fuzzy(self):
        state = UserState()
        state.add_clock(Clock("Room catches on fire", 6))

        # Partial match should work
        found = state.find_clock("fire")
        assert found is not None
        assert found.name == "Room catches on fire"

        # Fuzzy match
        found = state.find_clock("room fire")
        assert found is not None

    def test_find_clock_not_found(self):
        state = UserState()
        state.add_clock(Clock("Something", 4))

        # Too different
        found = state.find_clock("completely different")
        assert found is None

        # Empty state
        empty_state = UserState()
        found = empty_state.find_clock("anything")
        assert found is None

    def test_tick_clock(self):
        state = UserState()
        clock = Clock("Ticking Clock", 6)
        state.add_clock(clock)

        result = state.tick_clock("Ticking", 2)
        assert result is not None
        assert result.progress == 2
        assert len(state.history) == 2  # create + tick

    def test_remove_clock(self):
        state = UserState()
        clock = Clock("To Remove", 4)
        state.add_clock(clock)

        removed = state.remove_clock("To Remove")
        assert removed is True
        assert len(state.clocks) == 0
        assert len(state.history) == 2  # create + remove

        # Non-existent clock
        removed = state.remove_clock("Not Found")
        assert removed is False

    def test_undo_create(self):
        state = UserState()
        clock = Clock("Undoable", 4)
        state.add_clock(clock)

        assert len(state.clocks) == 1

        undone = state.undo_last_action()
        assert undone is True
        assert len(state.clocks) == 0

    def test_undo_tick(self):
        state = UserState()
        clock = Clock("Tick Test", 6)
        state.add_clock(clock)
        state.tick_clock("Tick Test", 3)

        assert clock.progress == 3

        undone = state.undo_last_action()
        assert undone is True
        assert clock.progress == 0

    def test_undo_remove(self):
        state = UserState()
        clock = Clock("Remove Test", 4)
        state.add_clock(clock)
        state.remove_clock("Remove Test")

        assert len(state.clocks) == 0

        undone = state.undo_last_action()
        assert undone is True
        assert len(state.clocks) == 1
        assert state.clocks[0].name == "Remove Test"

    def test_undo_empty_history(self):
        state = UserState()
        undone = state.undo_last_action()
        assert undone is False

    def test_clear_non_persistent(self):
        state = UserState()
        state.add_clock(Clock("Regular", 4))
        state.add_clock(Clock("Persistent", 6, persist=True))
        state.add_clock(Clock("Another Regular", 4))

        count, removed = state.clear_non_persistent()
        assert count == 2
        assert len(removed) == 2
        assert len(state.clocks) == 1
        assert state.clocks[0].name == "Persistent"

        # Test undo of clear all
        undone = state.undo_last_action()
        assert undone is True
        assert len(state.clocks) == 3  # All clocks restored

    def test_history_limit(self):
        state = UserState()
        # Add more actions than the limit (10)
        for i in range(15):
            clock = Clock(f"Clock {i}", 4)
            state.add_clock(clock)

        # History should be capped at 10
        assert len(state.history) <= 10


class TestClockRenderer:
    """Test SVG rendering."""

    def setup_method(self):
        self.renderer = ClockRenderer()
        self.output_dir = Path("test_output")
        self.output_dir.mkdir(exist_ok=True)

    def test_empty_clocks(self):
        svg = self.renderer.generate_svg([])
        assert svg is None

    def test_single_clock(self):
        clocks = [Clock("Single", 4, progress=2)]
        svg = self.renderer.generate_svg(clocks)

        assert svg is not None
        assert "Single" in svg
        assert "2/4" in svg
        assert "<circle" in svg
        assert "<path" in svg

    def test_multiple_clocks(self):
        clocks = [
            Clock("First", 4, progress=1),
            Clock("Second", 6, progress=3),
        ]
        svg = self.renderer.generate_svg(clocks)

        assert "First" in svg
        assert "Second" in svg
        assert "1/4" in svg
        assert "3/6" in svg

    def test_persistent_and_regular_separation(self):
        clocks = [
            Clock("Regular", 4),
            Clock("Persistent", 6, persist=True),
        ]
        svg = self.renderer.generate_svg(clocks)

        assert svg is not None
        # Both should be present
        assert "Regular" in svg
        assert "Persistent" in svg

    def test_segment_math(self):
        # Test edge cases for segment rendering
        renderer = ClockRenderer()

        # Single segment (360 degrees) with color
        path = renderer._create_segment(100, 100, 50, 0, 360, True, "#ff0000")
        assert "M 100 100" in path
        assert 'fill="#ff0000"' in path

        # Unfilled segment
        path = renderer._create_segment(100, 100, 50, 0, 90, False, "#ff0000")
        assert 'fill="none"' in path

    def test_clock_colors(self):
        renderer = ClockRenderer()

        # Test consistent coloring based on name
        clock1 = Clock("Test Clock", 4)
        clock2 = Clock("Another Clock", 6)
        clock3 = Clock("Test Clock", 4)  # Same name as clock1

        color1 = renderer._get_clock_color(clock1)
        color2 = renderer._get_clock_color(clock2)
        color3 = renderer._get_clock_color(clock3)

        # Same name should give same color
        assert color1 == color3

        # Different names should give different colors (high probability)
        assert color1 != color2

        # All should be valid hex colors
        for color in [color1, color2, color3]:
            assert color.startswith("#")
            assert len(color) == 7
            int(color[1:], 16)  # Should not raise exception

    def test_clock_color_seed(self):
        # Test that clock color seed is generated consistently
        clock = Clock("Test", 4)
        assert clock.color_seed is not None
        assert isinstance(clock.color_seed, int)

        # Same name should give same seed
        clock2 = Clock("Test", 6)
        assert clock.color_seed == clock2.color_seed

    def test_save_svg_file(self):
        clocks = [Clock("Save Test", 4, progress=2)]
        svg = self.renderer.generate_svg(clocks)
        filename = self.output_dir / "test_save.svg"

        self.renderer.save_svg_to_file(svg, str(filename))
        assert filename.exists()

        with open(filename) as f:
            content = f.read()
            assert "Save Test" in content

    @pytest.mark.skipif(
        not hasattr(ClockRenderer, "svg_to_png"), reason="cairosvg not available"
    )
    def test_png_conversion(self):
        clocks = [Clock("PNG Test", 6, progress=3)]
        svg = self.renderer.generate_svg(clocks)

        # Test with white background
        png_data = self.renderer.svg_to_png(svg, transparent_bg=False)
        assert isinstance(png_data, bytes)
        assert len(png_data) > 0

        # Test with transparent background
        png_data_transparent = self.renderer.svg_to_png(svg, transparent_bg=True)
        assert isinstance(png_data_transparent, bytes)
        assert len(png_data_transparent) > 0

    def test_generate_sample_images(self):
        """Generate sample images for visual inspection."""
        sample_scenarios = [
            # Basic clocks
            ([Clock("Empty Clock", 4)], "empty_clock"),
            ([Clock("Half Full", 8, progress=4)], "half_full"),
            ([Clock("Complete", 6, progress=6)], "complete_clock"),
            # Multiple sizes
            (
                [
                    Clock("Small", 3, progress=1),
                    Clock("Medium", 6, progress=3),
                    Clock("Large", 12, progress=8),
                ],
                "various_sizes",
            ),
            # Persistence mixing
            (
                [
                    Clock("Persistent 1", 4, progress=2, persist=True),
                    Clock("Persistent 2", 6, progress=5, persist=True),
                    Clock("Regular 1", 4, progress=1),
                    Clock("Regular 2", 8, progress=3),
                ],
                "persistent_and_regular",
            ),
            # Many clocks
            ([Clock(f"Clock {i}", 4, progress=i % 5) for i in range(8)], "many_clocks"),
            # Edge cases
            (
                [
                    Clock("Single Segment", 1, progress=1),
                    Clock("Twenty Segments", 20, progress=15),
                ],
                "edge_cases",
            ),
            # Game scenario
            (
                [
                    Clock("Room catches fire", 6, progress=2, persist=True),
                    Clock("Guards arrive", 4, progress=1),
                    Clock("Escape route blocked", 8, progress=5),
                    Clock("Ally betrayal", 4, progress=3),
                    Clock("The Tower", 4, progress=3),
                    Clock("Sparks fly", 4, progress=1),
                    Clock("Krenko snaps", 7, progress=3),
                ],
                "game_scenario",
            ),
        ]

        for clocks, name in sample_scenarios:
            svg = self.renderer.generate_svg(clocks)
            if svg:
                # Save SVG
                svg_filename = self.output_dir / f"sample_{name}.svg"
                self.renderer.save_svg_to_file(svg, str(svg_filename))

                # Save PNG if possible
                try:
                    png_filename = self.output_dir / f"sample_{name}.png"
                    self.renderer.save_png_to_file(
                        svg, str(png_filename), transparent_bg=True
                    )
                except ImportError:
                    pass  # cairosvg not available

    def test_wide_layout(self):
        """Test layout with many clocks in one row."""
        clocks = [Clock(f"Clock {i}", 4, progress=min(i, 4)) for i in range(6)]
        svg = self.renderer.generate_svg(clocks)

        # Should contain all clocks
        for i in range(6):
            assert f"Clock {i}" in svg


class TestIntegration:
    """Integration tests combining multiple components."""

    def test_full_workflow(self):
        """Test complete clock lifecycle."""
        state = UserState()
        renderer = ClockRenderer()

        # Create clocks
        state.add_clock(Clock("Mission Clock", 8, persist=True))
        state.add_clock(Clock("Complication", 6))

        # Progress some clocks
        state.tick_clock("Mission", 3)
        state.tick_clock("Complication", 4)

        # Generate visualization
        svg = renderer.generate_svg(state.clocks)
        assert svg is not None
        assert "Mission Clock" in svg
        assert "3/8" in svg
        assert "4/6" in svg

        # Undo and check
        state.undo_last_action()
        svg = renderer.generate_svg(state.clocks)
        assert "0/6" in svg  # Complication should be reset

    def test_fuzzy_matching_workflow(self):
        """Test fuzzy matching in realistic scenarios."""
        state = UserState()

        state.add_clock(Clock("Room catches on fire", 6))
        state.add_clock(Clock("Guards become suspicious", 8))
        state.add_clock(Clock("Escape route discovered", 4))

        # Fuzzy matches should work
        assert state.tick_clock("fire", 2) is not None
        assert state.tick_clock("guards", 1) is not None
        assert state.tick_clock("escape", 3) is not None

        # Check progress
        fire_clock = state.find_clock("Room catches on fire")
        guards_clock = state.find_clock("Guards become suspicious")
        escape_clock = state.find_clock("Escape route discovered")

        assert fire_clock.progress == 2
        assert guards_clock.progress == 1
        assert escape_clock.progress == 3


if __name__ == "__main__":
    # Run tests and generate sample images
    pytest.main([__file__, "-v"])

    # Generate samples separately for manual inspection
    test_renderer = TestClockRenderer()
    test_renderer.setup_method()
    test_renderer.test_generate_sample_images()
    print(f"Sample images generated in {test_renderer.output_dir}")
