import asyncio
import logging
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError

from app.errors import AppError
from app.models import Booking, Resource
from app.repositories import bookings, resources

logger = logging.getLogger(__name__)
MOSCOW = ZoneInfo("Europe/Moscow")
PENDING_MINUTES = 15


class BookingService:
    def __init__(self, sessions, calendar):
        self.sessions = sessions
        self.calendar = calendar

    def check_time(self, starts_at: datetime, ends_at: datetime):
        duration = ends_at - starts_at
        if ends_at <= starts_at:
            raise AppError("VALIDATION_ERROR", "Время окончания должно быть позже начала", [{"field": "ends_at", "issue": "business_rule", "message": "Окончание должно быть позже начала"}])
        if duration < timedelta(minutes=15):
            raise AppError("VALIDATION_ERROR", "Минимальная длительность брони — 15 минут", [{"field": "ends_at", "issue": "business_rule", "message": "Минимальная длительность — 15 минут"}])
        if duration > timedelta(hours=8):
            raise AppError("VALIDATION_ERROR", "Максимальная длительность брони — 8 часов", [{"field": "ends_at", "issue": "business_rule", "message": "Максимальная длительность — 8 часов"}])
        if starts_at.minute % 15 != 0 or starts_at.second or starts_at.microsecond:
            raise AppError("VALIDATION_ERROR", "Время начала должно быть кратно 15 минутам", [{"field": "starts_at", "issue": "business_rule", "message": "Минуты должны быть кратны 15"}])
        if starts_at <= datetime.now(UTC):
            raise AppError("VALIDATION_ERROR", "Нельзя бронировать прошедшее время", [{"field": "starts_at", "issue": "business_rule", "message": "Начало брони должно быть в будущем"}])

    def make_request_data(self, payload):
        return {
            "resource_id": payload.resource_id,
            "starts_at": payload.starts_at.astimezone(UTC).isoformat(),
            "ends_at": payload.ends_at.astimezone(UTC).isoformat(),
            "comment": payload.comment,
        }

    def booking_to_dict(self, booking):
        return {
            "id": booking.id,
            "resource_id": booking.resource_id,
            "user_id": booking.user_id,
            "starts_at": booking.starts_at.isoformat(),
            "ends_at": booking.ends_at.isoformat(),
            "status": booking.status,
            "comment": booking.comment,
            "created_at": booking.created_at.isoformat(),
            "calendar_data_stale": booking.calendar_data_stale,
        }

    async def create(self, user_id: int, payload, idempotency_key):
        request_data = self.make_request_data(payload)
        try:
            async with self.sessions() as session:
                async with session.begin():
                    # Блокировка строки пользователя нужна для лимита в 5 броней
                    # и для корректной обработки повторного Idempotency-Key.
                    await bookings.lock_user(session, user_id)

                    old_booking = await bookings.get_by_key(
                        session, user_id, idempotency_key
                    )
                    if old_booking is not None:
                        if old_booking.request_data != request_data:
                            raise AppError(
                                "IDEMPOTENCY_MISMATCH",
                                "Этот ключ уже использован с другими данными",
                            )
                        return old_booking.response_data

                    room = await resources.get_resource(session, payload.resource_id)
                    if room is None:
                        raise AppError("NOT_FOUND", "Переговорка не найдена")
                    if not room.is_active:
                        raise AppError("RESOURCE_INACTIVE", "Переговорка сейчас недоступна")

                    # Проверяем четверть часа по времени, которое передал клиент.
                    self.check_time(payload.starts_at, payload.ends_at)
                    starts_at = payload.starts_at.astimezone(UTC)
                    ends_at = payload.ends_at.astimezone(UTC)

                    now = datetime.now(UTC)
                    active_count = await bookings.count_active(session, user_id, now)
                    if active_count >= 5:
                        raise AppError(
                            "BOOKING_LIMIT_REACHED",
                            "У пользователя уже есть пять активных броней",
                        )

                    first_day = starts_at.astimezone(MOSCOW).date()
                    last_day = (ends_at - timedelta(microseconds=1)).astimezone(MOSCOW).date()
                    current_day = first_day
                    calendar_stale = False
                    while current_day <= last_day:
                        is_workday, used_fallback = await self.calendar.is_workday(current_day)
                        if not is_workday:
                            raise AppError(
                                "NON_WORKING_DAY",
                                "Бронировать можно только в рабочие дни",
                                [{"field": "starts_at", "issue": "business_rule", "message": "Нерабочий день"}],
                            )
                        calendar_stale = calendar_stale or used_fallback
                        current_day += timedelta(days=1)

                    if await bookings.has_overlap(session, room.id, starts_at, ends_at):
                        raise AppError("SLOT_TAKEN", "Это время уже занято")

                    new_booking = Booking(
                        resource_id=room.id,
                        user_id=user_id,
                        starts_at=starts_at,
                        ends_at=ends_at,
                        status="pending",
                        comment=payload.comment,
                        created_at=now,
                        calendar_data_stale=calendar_stale,
                        idempotency_key=idempotency_key,
                        request_data=request_data,
                        response_data={},
                    )
                    session.add(new_booking)
                    await session.flush()

                    result = self.booking_to_dict(new_booking)
                    new_booking.response_data = result
                    return result

        except IntegrityError as error:
            # PostgreSQL code 23P01 означает нарушение exclusion constraint.
            sql_state = getattr(error.orig, "sqlstate", None)
            if sql_state == "23P01":
                raise AppError("SLOT_TAKEN", "Это время уже занято") from error
            raise

    async def get(self, user_id: int, booking_id: int):
        async with self.sessions() as session:
            row = await bookings.get_booking(session, booking_id)
            if row is None:
                raise AppError("NOT_FOUND", "Бронь не найдена")
            if row.user_id != user_id:
                raise AppError("FORBIDDEN", "Можно просматривать только свои брони")
            return row

    async def change_state(self, user_id: int, booking_id: int, new_status: str):
        async with self.sessions() as session:
            async with session.begin():
                row = await bookings.get_booking(session, booking_id, lock=True)
                if row is None:
                    raise AppError("NOT_FOUND", "Бронь не найдена")
                if row.user_id != user_id:
                    raise AppError("FORBIDDEN", "Можно изменять только свои брони")

                if new_status == "confirmed":
                    expires_at = row.created_at + timedelta(minutes=PENDING_MINUTES)
                    if row.status != "pending" or datetime.now(UTC) >= expires_at:
                        raise AppError("INVALID_STATE", "Эту бронь уже нельзя подтвердить")
                elif row.status == "cancelled":
                    raise AppError("INVALID_STATE", "Бронь уже отменена")

                row.status = new_status
                await session.flush()
                return row

    async def list(self, user_id, resource_id, status, from_time, to_time, sort, limit, offset):
        sort_name = sort.removeprefix("-")
        sort_columns = {
            "starts_at": Booking.starts_at,
            "created_at": Booking.created_at,
        }
        if sort_name not in sort_columns:
            raise AppError("INVALID_REQUEST", "Недопустимое значение параметра sort")

        filters = []
        if resource_id is not None:
            filters.append(Booking.resource_id == resource_id)
        if status is not None:
            filters.append(Booking.status == status)
        if from_time is not None:
            filters.append(Booking.starts_at >= from_time.astimezone(UTC))
        if to_time is not None:
            filters.append(Booking.starts_at < to_time.astimezone(UTC))

        async with self.sessions() as session:
            items, total = await bookings.get_booking_page(
                session,
                user_id,
                filters,
                sort_columns[sort_name],
                sort.startswith("-"),
                limit,
                offset,
            )
            return {
                "data": items,
                "pagination": {
                    "total": total,
                    "limit": limit,
                    "offset": offset,
                    "has_more": offset + limit < total,
                },
            }

    async def availability(self, resource_id: int, day: date):
        day_start = datetime.combine(day, time.min, tzinfo=MOSCOW).astimezone(UTC)
        day_end = day_start + timedelta(days=1)
        async with self.sessions() as session:
            room = await resources.get_resource(session, resource_id)
            if room is None:
                raise AppError("NOT_FOUND", "Переговорка не найдена")
            busy = await bookings.get_for_day(session, resource_id, day_start, day_end)

        free_slots = []
        cursor = day_start
        for row in busy:
            if cursor < row.starts_at:
                free_slots.append({"starts_at": cursor, "ends_at": row.starts_at})
            if row.ends_at > cursor:
                cursor = row.ends_at
        if cursor < day_end:
            free_slots.append({"starts_at": cursor, "ends_at": day_end})

        return {"resource_id": resource_id, "date": day, "slots": free_slots}

    async def expire_old_bookings(self):
        cutoff = datetime.now(UTC) - timedelta(minutes=PENDING_MINUTES)
        async with self.sessions.begin() as session:
            await bookings.cancel_old_pending(session, cutoff)

    async def expiration_loop(self, interval: int):
        while True:
            try:
                await self.expire_old_bookings()
            except Exception:
                logger.exception("Не получилось отменить просроченные брони")
            await asyncio.sleep(interval)
