import asyncio
import logging
from datetime import UTC, datetime, time, timedelta, timezone

from sqlalchemy.exc import IntegrityError

from app.errors import Problem
from app.models import Booking
from app.repositories import bookings
from app.schemas import BookingResponse
from app.services.resources import find_resource, page_result


MSK = timezone(timedelta(hours=3))
PENDING_TTL = timedelta(minutes=15)
SORT_FIELDS = {"starts_at": Booking.starts_at, "created_at": Booking.created_at}
logger = logging.getLogger(__name__)


def rule_error(field, message, code="VALIDATION_ERROR"):
    return Problem(code, message, [{"field": field, "issue": "business_rule", "message": message}])


def check_times(start, end):
    if start <= datetime.now(UTC):
        raise rule_error("starts_at", "Бронь должна начинаться в будущем")
    local_start = start.astimezone(MSK)
    if local_start.minute % 15 or local_start.second or local_start.microsecond:
        raise rule_error("starts_at", "Начало должно быть кратно 15 минутам")
    if not timedelta(minutes=15) <= end - start <= timedelta(hours=8):
        raise rule_error("ends_at", "Длительность должна быть от 15 минут до 8 часов")


async def get_owned_booking(session, user_id, booking_id, lock=False):
    row = await bookings.by_id(session, booking_id, lock)
    if row is None:
        raise Problem("NOT_FOUND", "Бронь не найдена")
    if row.user_id != user_id:
        raise Problem("FORBIDDEN", "Операция доступна только владельцу брони")
    return row


class BookingService:
    def __init__(self, sessions, calendar):
        self.sessions = sessions
        self.calendar = calendar

    async def create(self, user_id, payload, key):
        start = payload.starts_at
        end = payload.ends_at
        try:
            async with self.sessions.begin() as session:
                # Один пользователь не может одновременно пройти проверку лимита дважды.
                await bookings.lock_user(session, user_id)
                previous = await bookings.by_key(session, user_id, key)
                if previous:
                    original = previous.original_response
                    if (
                        previous.resource_id != payload.resource_id
                        or previous.starts_at != start
                        or previous.ends_at != end
                        or previous.comment != payload.comment
                    ):
                        raise Problem("IDEMPOTENCY_MISMATCH", "Ключ уже использован для другой брони")
                    return original

                room = await find_resource(session, payload.resource_id)
                if not room.is_active:
                    raise Problem("RESOURCE_INACTIVE", "Переговорка выключена")
                check_times(start, end)
                first_day = start.astimezone(MSK).date()
                last_day = (end - timedelta(microseconds=1)).astimezone(MSK).date()
                stale = False
                day = first_day
                while day <= last_day:
                    working, fallback = await self.calendar.workday(day)
                    if not working:
                        raise rule_error("starts_at", "Бронь попадает на нерабочий день", "NON_WORKING_DAY")
                    stale = stale or fallback
                    day += timedelta(days=1)

                now = datetime.now(UTC)
                if start <= now:
                    raise rule_error("starts_at", "Бронь должна начинаться в будущем")
                if await bookings.count_active(session, user_id, now) >= 5:
                    raise Problem("BOOKING_LIMIT_REACHED", "Достигнут лимит в пять активных броней")
                if await bookings.has_overlap(session, room.id, start, end):
                    raise Problem("SLOT_TAKEN", "Это время уже занято")

                row = Booking(
                    resource_id=room.id,
                    user_id=user_id,
                    starts_at=start.astimezone(UTC),
                    ends_at=end.astimezone(UTC),
                    comment=payload.comment,
                    status="pending",
                    created_at=now,
                    calendar_data_stale=stale,
                    idempotency_key=key,
                    original_response={},
                )
                session.add(row)
                await session.flush()
                row.original_response = BookingResponse.model_validate(row).model_dump(mode="json")
                return row.original_response
        except IntegrityError as error:
            if getattr(error.orig, "sqlstate", None) == "23P01":
                raise Problem("SLOT_TAKEN", "Это время уже занято") from error
            raise

    async def get(self, user_id, booking_id):
        async with self.sessions() as session:
            return await get_owned_booking(session, user_id, booking_id)

    async def change_state(self, user_id, booking_id, new_state):
        async with self.sessions.begin() as session:
            row = await get_owned_booking(session, user_id, booking_id, lock=True)
            if new_state == "confirmed":
                if row.status != "pending" or row.created_at + PENDING_TTL <= datetime.now(UTC):
                    raise Problem("INVALID_STATE", "Подтвердить можно только непросроченную бронь в ожидании")
            elif row.status == "cancelled":
                raise Problem("INVALID_STATE", "Бронь уже отменена")
            row.status = new_state
            return row

    async def list(self, user_id, room, status, from_time, to_time, sort, limit, offset):
        name = sort.removeprefix("-")
        column = SORT_FIELDS.get(name)
        if column is None:
            raise Problem("INVALID_REQUEST", "Недопустимое значение параметра sort")
        order = (column.desc(), Booking.id.desc()) if sort.startswith("-") else (column, Booking.id)
        filters = []
        if room is not None:
            filters.append(Booking.resource_id == room)
        if status is not None:
            filters.append(Booking.status == status)
        if from_time is not None:
            filters.append(Booking.starts_at >= from_time)
        if to_time is not None:
            filters.append(Booking.starts_at < to_time)
        async with self.sessions() as session:
            data, total = await bookings.page(session, user_id, filters, order, limit, offset)
            return page_result(data, total, limit, offset)

    async def availability(self, resource_id, day):
        start = datetime.combine(day, time.min, tzinfo=MSK)
        end = start + timedelta(days=1)
        async with self.sessions() as session:
            await find_resource(session, resource_id)
            reservations = await bookings.occupied(session, resource_id, start, end)
        slots = []
        cursor = start
        for row in reservations:
            if cursor < row.starts_at:
                slots.append({"starts_at": cursor, "ends_at": row.starts_at})
            cursor = max(cursor, row.ends_at)
        if cursor < end:
            slots.append({"starts_at": cursor, "ends_at": end})
        return {"resource_id": resource_id, "date": day, "slots": slots}

    async def expire_pending(self):
        async with self.sessions.begin() as session:
            await bookings.expire(session, datetime.now(UTC) - PENDING_TTL)

    async def expiration_loop(self, interval):
        while True:
            try:
                await self.expire_pending()
            except Exception:
                logger.exception("Не удалось отменить просроченные брони")
            await asyncio.sleep(interval)
