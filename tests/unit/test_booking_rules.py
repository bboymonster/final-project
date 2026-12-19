from datetime import UTC, datetime, timedelta

import pytest

from app.errors import AppError
from app.services.bookings import BookingService


def test_booking_must_be_at_least_15_minutes():
    service = BookingService(None, None)
    start = datetime.now(UTC) + timedelta(days=2)

    with pytest.raises(AppError) as error:
        service.check_time(start, start + timedelta(minutes=10))

    assert error.value.code == "VALIDATION_ERROR"
    assert error.value.details


def test_booking_cannot_be_longer_than_8_hours():
    service = BookingService(None, None)
    start = datetime.now(UTC) + timedelta(days=2)

    with pytest.raises(AppError) as error:
        service.check_time(start, start + timedelta(hours=9))

    assert error.value.code == "VALIDATION_ERROR"


def test_booking_start_must_be_quarter_hour():
    service = BookingService(None, None)
    start = datetime.now(UTC) + timedelta(days=2)
    start = start.replace(minute=7, second=0, microsecond=0)

    with pytest.raises(AppError) as error:
        service.check_time(start, start + timedelta(hours=1))

    assert error.value.code == "VALIDATION_ERROR"
