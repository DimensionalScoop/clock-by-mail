"""Pytest configuration and fixtures."""

import tempfile
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def temp_output_dir():
    """Create temporary directory for test outputs."""
    temp_dir = Path(tempfile.mkdtemp(prefix="clock_test_"))
    yield temp_dir
    # Cleanup after tests if needed
    # shutil.rmtree(temp_dir)


@pytest.fixture
def sample_clocks():
    """Provide sample clocks for testing."""
    from models import Clock

    return [
        Clock("Test Clock 1", 4, progress=2),
        Clock("Test Clock 2", 6, progress=0, persist=True),
        Clock("Test Clock 3", 8, progress=7),
    ]


@pytest.fixture
def renderer():
    """Provide ClockRenderer instance."""
    from renderer import ClockRenderer

    return ClockRenderer()


@pytest.fixture
def user_state():
    """Provide fresh UserState instance."""
    from models import UserState

    return UserState()
