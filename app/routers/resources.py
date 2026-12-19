from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response

from app.routers.dependencies import CurrentUser, Page
from app.schemas import CreateResource, ResourcePage, ResourceResponse
from app.services.resources import ResourceService

router = APIRouter(prefix="/resources")


def get_service(request: Request):
    return request.app.state.resource_service


Service = Annotated[ResourceService, Depends(get_service)]


@router.get("", response_model=ResourcePage, operation_id="listResources")
async def list_resources(
    user: CurrentUser,
    service: Service,
    page: Page,
    is_active: bool | None = None,
):
    return await service.list(is_active, *page)


@router.post("", response_model=ResourceResponse, status_code=201, operation_id="createResource")
async def create_resource(
    payload: CreateResource,
    response: Response,
    user: CurrentUser,
    service: Service,
):
    room = await service.create(user, payload)
    response.headers["Location"] = f"/api/v1/resources/{room.id}"
    return room


@router.get("/{resource_id}", response_model=ResourceResponse, operation_id="getResource")
async def get_resource(
    resource_id: Annotated[int, Path(ge=1)],
    user: CurrentUser,
    service: Service,
):
    return await service.get(resource_id)
