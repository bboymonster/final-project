from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Path, Query, Request, Response
from pydantic import AwareDatetime

from app.errors import Problem
from app.routers.dependencies import CurrentUser, Page, RoomId
from app.schemas import MAX_ID, AvailabilityResponse, BookingPage, BookingResponse, BookingStatus, CreateBooking
from app.services.bookings import BookingService


router = APIRouter()


def booking_service(request: Request) -> BookingService:
    return request.app.state.bookings


Service = Annotated[BookingService, Depends(booking_service)]
BookingId = Annotated[int, Path(ge=1, le=MAX_ID)]


@router.post("/bookings", response_model=BookingResponse, status_code=201, operation_id="createBooking")
async def create_booking(
    payload: CreateBooking,
    response: Response,
    user: CurrentUser,
    service: Service,
    key: Annotated[UUID | None, Header(alias="Idempotency-Key")] = None,
    x_key: Annotated[UUID | None, Header(alias="X-Idempotency-Key")] = None,
):
    if key is not None and x_key is not None and key != x_key:
        raise Problem("INVALID_REQUEST", "Заголовки идемпотентности должны совпадать")
    key = key if key is not None else x_key
    if key is None:
        raise Problem("INVALID_REQUEST", "Укажите заголовок Idempotency-Key")
    booking = await service.create(user.id, payload, key)
    response.headers["Location"] = f"/api/v1/bookings/{booking['id']}"
    return booking


@router.get("/bookings", response_model=BookingPage, operation_id="listBookings")
async def list_bookings(
    user: CurrentUser,
    service: Service,
    page: Page,
    resource_id: Annotated[int | None, Query(ge=1, le=MAX_ID)] = None,
    status: BookingStatus | None = None,
    from_time: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    to_time: Annotated[AwareDatetime | None, Query(alias="to")] = None,
    sort: str = "starts_at",
):
    return await service.list(user.id, resource_id, status, from_time, to_time, sort, *page)


@router.get("/bookings/{booking_id}", response_model=BookingResponse, operation_id="getBooking")
async def get_booking(booking_id: BookingId, user: CurrentUser, service: Service):
    return await service.get(user.id, booking_id)


@router.post("/bookings/{booking_id}/confirm", response_model=BookingResponse, operation_id="confirmBooking")
async def confirm(booking_id: BookingId, user: CurrentUser, service: Service):
    return await service.change_state(user.id, booking_id, "confirmed")


@router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse, operation_id="cancelBooking")
async def cancel(booking_id: BookingId, user: CurrentUser, service: Service):
    return await service.change_state(user.id, booking_id, "cancelled")


@router.get(
    "/resources/{resource_id}/availability",
    response_model=AvailabilityResponse,
    operation_id="getResourceAvailability",
)
async def availability(resource_id: RoomId, date: date, user: CurrentUser, service: Service):
    return await service.availability(resource_id, date)
