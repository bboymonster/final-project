from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Path, Query, Request, Response
from pydantic import AwareDatetime

from app.routers.dependencies import CurrentUser, Page
from app.schemas import BookingPage, BookingResponse, BookingStatus, CreateBooking
from app.services.bookings import BookingService

router = APIRouter()


def get_service(request: Request):
    return request.app.state.booking_service


Service = Annotated[BookingService, Depends(get_service)]


@router.post("/bookings", response_model=BookingResponse, status_code=201, operation_id="createBooking")
async def create_booking(
    payload: CreateBooking,
    response: Response,
    user: CurrentUser,
    service: Service,
    key: Annotated[UUID | None, Header(alias="Idempotency-Key")] = None,
    old_key: Annotated[UUID | None, Header(alias="X-Idempotency-Key")] = None,
):
    if key is not None and old_key is not None and key != old_key:
        from app.errors import AppError
        raise AppError("INVALID_REQUEST", "Ключи идемпотентности не совпадают")
    key = key or old_key
    if key is None:
        from app.errors import AppError
        raise AppError("INVALID_REQUEST", "Нужен заголовок Idempotency-Key")

    booking = await service.create(user.id, payload, key)
    response.headers["Location"] = f"/api/v1/bookings/{booking['id']}"
    return booking


@router.get("/bookings", response_model=BookingPage, operation_id="listBookings")
async def list_bookings(
    user: CurrentUser,
    service: Service,
    page: Page,
    resource_id: Annotated[int | None, Query(ge=1)] = None,
    status: BookingStatus | None = None,
    from_time: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    to_time: Annotated[AwareDatetime | None, Query(alias="to")] = None,
    sort: str = "starts_at",
):
    return await service.list(
        user.id, resource_id, status, from_time, to_time, sort, *page
    )


@router.get("/bookings/{booking_id}", response_model=BookingResponse, operation_id="getBooking")
async def get_booking(
    booking_id: Annotated[int, Path(ge=1)],
    user: CurrentUser,
    service: Service,
):
    return await service.get(user.id, booking_id)


@router.post("/bookings/{booking_id}/confirm", response_model=BookingResponse, operation_id="confirmBooking")
async def confirm_booking(
    booking_id: Annotated[int, Path(ge=1)],
    user: CurrentUser,
    service: Service,
):
    return await service.change_state(user.id, booking_id, "confirmed")


@router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse, operation_id="cancelBooking")
async def cancel_booking(
    booking_id: Annotated[int, Path(ge=1)],
    user: CurrentUser,
    service: Service,
):
    return await service.change_state(user.id, booking_id, "cancelled")


@router.get(
    "/resources/{resource_id}/availability",
    operation_id="getResourceAvailability",
)
async def resource_availability(
    resource_id: Annotated[int, Path(ge=1)],
    date: date,
    user: CurrentUser,
    service: Service,
):
    return await service.availability(resource_id, date)
