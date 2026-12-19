from typing import Annotated

from fastapi import APIRouter, Depends

from app.routers.dependencies import get_auth_service
from app.schemas import TokenRequest, TokenResponse
from app.services.auth import AuthService

router = APIRouter()


@router.post("/auth/token", response_model=TokenResponse, operation_id="issueToken")
async def issue_token(
    payload: TokenRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    token = await service.login(payload.username, payload.password)
    return TokenResponse(access_token=token)
