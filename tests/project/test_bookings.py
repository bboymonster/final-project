import asyncio
from datetime import datetime, timedelta

import pytest

from tests.acceptance.conftest import assert_error_shape, idem, next_working_day, slot


pytestmark = pytest.mark.asyncio


async def test_replay_returns_original_after_confirmation(alice, booking_payload):
    key = idem()
    created = await alice.post("/bookings", json=booking_payload, headers=key)
    assert created.status_code == 201
    confirmed = await alice.post(f"/bookings/{created.json()['id']}/confirm")
    assert confirmed.status_code == 200

    replay = await alice.post("/bookings", json=booking_payload, headers=key)
    assert replay.status_code == 201
    assert replay.json() == created.json()
    assert replay.headers["location"] == created.headers["location"]


async def test_parallel_replay_creates_one_booking(alice, booking_payload):
    key = idem()
    first, second = await asyncio.gather(
        alice.post("/bookings", json=booking_payload, headers=key),
        alice.post("/bookings", json=booking_payload, headers=key),
    )
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()


async def test_only_one_user_can_take_the_same_slot(alice, bob, booking_payload):
    first, second = await asyncio.gather(
        alice.post("/bookings", json=booking_payload, headers=idem()),
        bob.post("/bookings", json=booking_payload, headers=idem()),
    )
    if second.status_code == 201:
        await bob.post(f"/bookings/{second.json()['id']}/cancel")
    assert sorted([first.status_code, second.status_code]) == [201, 409]
    conflict = first if first.status_code == 409 else second
    assert_error_shape(conflict.json(), "SLOT_TAKEN")


async def test_booking_cannot_cross_into_saturday(alice, resource):
    day = next_working_day()
    friday = day + timedelta(days=4 - day.weekday())
    payload = slot(resource["id"], hour=23, day=friday)
    start = datetime.fromisoformat(payload["starts_at"])
    payload["ends_at"] = (start + timedelta(hours=2)).isoformat()

    response = await alice.post("/bookings", json=payload, headers=idem())
    assert response.status_code == 422
    assert_error_shape(response.json(), "NON_WORKING_DAY")


async def test_other_user_cannot_read_booking(alice, bob, booking_payload):
    created = await alice.post("/bookings", json=booking_payload, headers=idem())
    assert created.status_code == 201
    denied = await bob.get(f"/bookings/{created.json()['id']}")
    assert denied.status_code == 403
    response = await bob.get("/bookings", params={"resource_id": booking_payload["resource_id"]})
    assert response.status_code == 200
    assert response.json()["data"] == []
