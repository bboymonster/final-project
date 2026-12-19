"""Тесты индивидуального расширения: оборудование переговорок."""

import pytest

pytestmark = pytest.mark.asyncio


async def test_admin_can_add_projector(admin, resource):
    response = await admin.post(
        "/equipment",
        json={"resource_id": resource["id"], "kind": "projector"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["resource_id"] == resource["id"]
    assert response.json()["kind"] == "projector"
    assert response.headers["Location"].endswith(str(response.json()["id"]))


async def test_employee_cannot_add_equipment(alice, resource):
    response = await alice.post(
        "/equipment",
        json={"resource_id": resource["id"], "kind": "board"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


async def test_same_equipment_cannot_be_added_twice(admin, resource):
    payload = {"resource_id": resource["id"], "kind": "video"}
    first = await admin.post("/equipment", json=payload)
    second = await admin.post("/equipment", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "EQUIPMENT_EXISTS"


async def test_equipment_cannot_be_added_to_inactive_room(admin, inactive_resource):
    response = await admin.post(
        "/equipment",
        json={"resource_id": inactive_resource["id"], "kind": "projector"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "RESOURCE_INACTIVE"


async def test_list_equipment_for_room(admin, resource):
    await admin.post(
        "/equipment",
        json={"resource_id": resource["id"], "kind": "projector"},
    )
    await admin.post(
        "/equipment",
        json={"resource_id": resource["id"], "kind": "board"},
    )

    response = await admin.get("/equipment", params={"resource_id": resource["id"]})
    assert response.status_code == 200
    assert {item["kind"] for item in response.json()["data"]} == {"projector", "board"}


async def test_filter_rooms_by_equipment(admin, alice, resource):
    await admin.post(
        "/equipment",
        json={"resource_id": resource["id"], "kind": "projector"},
    )

    response = await alice.get("/equipment/rooms", params={"kind": "projector"})
    assert response.status_code == 200
    room_ids = {room["id"] for room in response.json()["data"]}
    assert resource["id"] in room_ids


async def test_unknown_equipment_returns_404(alice):
    response = await alice.get("/equipment/99999999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


async def test_two_admin_requests_cannot_add_same_equipment_at_once(admin, resource):
    import asyncio

    payload = {"resource_id": resource["id"], "kind": "projector"}
    first, second = await asyncio.gather(
        admin.post("/equipment", json=payload),
        admin.post("/equipment", json=payload),
    )

    assert sorted([first.status_code, second.status_code]) == [201, 409]


async def test_equipment_kind_is_unique_per_room_but_other_kind_is_allowed(admin, resource):
    projector = await admin.post(
        "/equipment",
        json={"resource_id": resource["id"], "kind": "projector"},
    )
    board = await admin.post(
        "/equipment",
        json={"resource_id": resource["id"], "kind": "board"},
    )

    assert projector.status_code == 201
    assert board.status_code == 201
