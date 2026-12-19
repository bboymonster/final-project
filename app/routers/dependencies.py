from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.services.auth import AuthService
from app.models import User


bearer = HTTPBearer(auto_error=False)


def get_auth_service(request: Request):
    return request.app.state.auth_service


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    service: AuthService = request.app.state.auth_service
    token = credentials.credentials if credentials else None
    return await service.get_user(token)


CurrentUser = Annotated[User, Depends(get_current_user)]


def pagination(
    limit: Annotated[int, Query(ge=1)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return min(limit, 100), offset


Page = Annotated[tuple[int, int], Depends(pagination)]
