"""Tests for UTC datetime behaviour."""

from datetime import UTC, datetime

from app.database import UTCDateTime


def test_utc_datetime_result_is_timezone_aware():
    """UTCDateTime always returns tz-aware UTC values."""
    converter = UTCDateTime()
    result = converter.process_result_value(datetime(2026, 1, 1), object())
    assert result is not None
    assert result.tzinfo is UTC
    assert result.utcoffset().total_seconds() == 0
