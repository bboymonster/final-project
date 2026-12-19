import asyncio

import pytest

from .conftest import assert_error_shape, idem

pytestmark = pytest.mark.asyncio


async def test_two_users_cannot_book_the_same_room_and_time(alice, bob, booking_payload):
    first, second = await asyncio.gather(
        alice.post("/bookings", json=booking_payload, headers=idem()),
        bob.post("/bookings", json=booking_payload, headers=idem()),
    )

    assert sorted([first.status_code, second.status_code]) == [201, 409]
    conflict = first if first.status_code == 409 else second
    assert_error_shape(conflict.json(), "SLOT_TAKEN")

    # Bob's fixture не удаляет брони автоматически, поэтому убираем её здесь,
    # если именно его запрос успел создать запись.
    if second.status_code == 201:
        await bob.post(f"/bookings/{second.json()['id']}/cancel")
