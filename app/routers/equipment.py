from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from app.routers.dependencies import CurrentUser, Page
from app.schemas import MAX_ID, CreateEquipment, EquipmentKind, EquipmentList, EquipmentResponse, ResourcePage
from app.services.equipment import EquipmentService


router = APIRouter(prefix="/equipment")


def equipment_service(request: Request) -> EquipmentService:
    return request.app.state.equipment


Service = Annotated[EquipmentService, Depends(equipment_service)]


@router.post("", response_model=EquipmentResponse, status_code=201, operation_id="createEquipment")
async def create_equipment(payload: CreateEquipment, response: Response, user: CurrentUser, service: Service):
    item = await service.create(user, payload.resource_id, payload.kind)
    response.headers["Location"] = f"/api/v1/equipment/{item.id}"
    return item


@router.get("", response_model=EquipmentList, operation_id="listEquipment")
async def list_equipment(
    resource_id: Annotated[int, Query(ge=1, le=MAX_ID)],
    user: CurrentUser,
    service: Service,
):
    return await service.list(resource_id)


@router.get("/rooms", response_model=ResourcePage, operation_id="listRoomsWithEquipment")
async def list_rooms(kind: EquipmentKind, user: CurrentUser, service: Service, page: Page):
    return await service.rooms(kind, *page)


@router.get("/{equipment_id}", response_model=EquipmentResponse, operation_id="getEquipment")
async def get_equipment(equipment_id: Annotated[int, Path(ge=1, le=MAX_ID)], user: CurrentUser, service: Service):
    return await service.get(equipment_id)
