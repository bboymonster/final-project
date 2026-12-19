from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from app.routers.dependencies import CurrentUser, Page
from app.schemas import (
    CreateEquipment,
    EquipmentKind,
    EquipmentList,
    EquipmentResponse,
    ResourcePage,
)
from app.services.equipment import EquipmentService

router = APIRouter(prefix="/equipment")


def get_service(request: Request):
    return request.app.state.equipment_service


Service = Annotated[EquipmentService, Depends(get_service)]


@router.get("", response_model=EquipmentList, operation_id="listEquipment")
async def list_equipment(
    resource_id: Annotated[int, Query(ge=1)],
    user: CurrentUser,
    service: Service,
):
    return await service.list_for_room(resource_id)


@router.post("", response_model=EquipmentResponse, status_code=201, operation_id="createEquipment")
async def create_equipment(
    payload: CreateEquipment,
    response: Response,
    user: CurrentUser,
    service: Service,
):
    item = await service.create(user, payload.resource_id, payload.kind)
    response.headers["Location"] = f"/api/v1/equipment/{item.id}"
    return item


@router.get("/rooms", response_model=ResourcePage, operation_id="listRoomsWithEquipment")
async def rooms_with_equipment(
    kind: EquipmentKind,
    user: CurrentUser,
    service: Service,
    page: Page,
):
    return await service.rooms_with_kind(kind, *page)


@router.get("/{equipment_id}", response_model=EquipmentResponse, operation_id="getEquipment")
async def get_equipment(
    equipment_id: Annotated[int, Path(ge=1)],
    user: CurrentUser,
    service: Service,
):
    return await service.get(equipment_id)
