import asyncio
from uuid import uuid4

import pytest

from tests.acceptance.conftest import assert_error_shape


pytestmark = pytest.mark.asyncio


async def test_equipment_can_be_read_by_employee(admin, alice, resource):
    payload = {"resource_id": resource["id"], "kind": "projector"}
    created = await admin.post("/equipment", json=payload)
    assert created.status_code == 201
    url = created.headers["Location"].removeprefix("/api/v1")
    fetched = await alice.get(url)
    assert fetched.status_code == 200
    assert fetched.json() == {"id": created.json()["id"], **payload}


async def test_employee_cannot_add_equipment(alice, resource):
    response = await alice.post("/equipment", json={"resource_id": resource["id"], "kind": "board"})
    assert response.status_code == 403
    assert_error_shape(response.json(), "FORBIDDEN")


async def test_duplicate_equipment_conflicts_even_in_parallel(admin, resource):
    payload = {"resource_id": resource["id"], "kind": "projector"}
    responses = await asyncio.gather(*(admin.post("/equipment", json=payload) for _ in range(2)))
    assert sorted(response.status_code for response in responses) == [201, 409]
    conflict = next(response for response in responses if response.status_code == 409)
    assert_error_shape(conflict.json(), "EQUIPMENT_EXISTS")


async def test_equipment_requires_active_room(admin, inactive_resource):
    response = await admin.post("/equipment", json={"resource_id": inactive_resource["id"], "kind": "board"})
    assert response.status_code == 409
    assert_error_shape(response.json(), "RESOURCE_INACTIVE")


async def test_equipment_list_only_includes_requested_room(admin, alice, resource):
    for kind in ("board", "video"):
        response = await admin.post("/equipment", json={"resource_id": resource["id"], "kind": kind})
        assert response.status_code == 201
    result = await alice.get("/equipment", params={"resource_id": resource["id"]})
    assert result.status_code == 200
    assert [(item["resource_id"], item["kind"]) for item in result.json()["data"]] == [
        (resource["id"], "board"), (resource["id"], "video"),
    ]


async def test_room_filter_uses_equipment_kind(admin, alice, resource):
    created = await admin.post("/resources", json={"name": f"No video {uuid4().hex[:8]}", "capacity": 4})
    assert created.status_code == 201
    response = await admin.post("/equipment", json={"resource_id": resource["id"], "kind": "video"})
    assert response.status_code == 201

    offset = 0
    room_ids = []
    while True:
        response = await alice.get("/equipment/rooms", params={"kind": "video", "limit": 100, "offset": offset})
        assert response.status_code == 200
        page = response.json()
        room_ids.extend(room["id"] for room in page["data"])
        if not page["pagination"]["has_more"]:
            break
        offset += 100
    assert resource["id"] in room_ids
    assert created.json()["id"] not in room_ids
