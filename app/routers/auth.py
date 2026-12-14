from typing import Annotated

from fastapi import APIRouter, Depends

from app.routers.dependencies import auth_service
from app.schemas import TokenRequest, TokenResponse
from app.services.auth import AuthService


router = APIRouter()


@router.post("/auth/token", response_model=TokenResponse, operation_id="issueToken")
async def issue_token(payload: TokenRequest, service: Annotated[AuthService, Depends(auth_service)]):
    return TokenResponse(access_token=await service.issue(payload.username, payload.password))
