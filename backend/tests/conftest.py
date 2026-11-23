"""Keep synthetic transport tests away from real account admission state."""

import pytest


@pytest.fixture(autouse=True)
def isolated_rate_limit_state(tmp_path, monkeypatch):
    monkeypatch.setenv("API_RATE_LIMIT_DIR", str(tmp_path / "rate-limits"))
