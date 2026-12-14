from typing import Annotated

from fastapi import Depends, Path, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.models import User
from app.schemas import MAX_ID
from app.services.auth import AuthService
from app.services.resources import ResourceService


bearer = HTTPBearer(auto_error=False)
RoomId = Annotated[int, Path(ge=1, le=MAX_ID)]


def auth_service(request: Request) -> AuthService:
    return request.app.state.auth


def resource_service(request: Request) -> ResourceService:
    return request.app.state.resources


async def current_user(
    service: Annotated[AuthService, Depends(auth_service)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    return await service.identify(credentials.credentials if credentials else None)


CurrentUser = Annotated[User, Depends(current_user)]


def pagination(
    limit: Annotated[int, Query(ge=1, le=MAX_ID)] = 20,
    offset: Annotated[int, Query(ge=0, le=MAX_ID)] = 0,
) -> tuple[int, int]:
    return min(limit, 100), offset


Page = Annotated[tuple[int, int], Depends(pagination)]
