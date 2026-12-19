from sqlalchemy import func, select, update

from app.models import Booking, User


async def lock_user(session, user_id: int):
    await session.scalar(select(User.id).where(User.id == user_id).with_for_update())


async def get_by_key(session, user_id: int, key):
    query = select(Booking).where(
        Booking.user_id == user_id,
        Booking.idempotency_key == key,
    )
    return await session.scalar(query)


async def get_booking(session, booking_id: int, lock: bool = False):
    query = select(Booking).where(Booking.id == booking_id)
    if lock:
        query = query.with_for_update()
    return await session.scalar(query)


async def get_owned_booking(session, user_id: int, booking_id: int, lock: bool = False):
    query = select(Booking).where(
        Booking.id == booking_id,
        Booking.user_id == user_id,
    )
    if lock:
        query = query.with_for_update()
    return await session.scalar(query)


async def count_active(session, user_id: int, now):
    query = select(func.count()).select_from(Booking).where(
        Booking.user_id == user_id,
        Booking.status.in_(["pending", "confirmed"]),
        Booking.ends_at > now,
    )
    return await session.scalar(query)


async def has_overlap(session, resource_id: int, starts_at, ends_at):
    query = select(
        select(Booking.id)
        .where(
            Booking.resource_id == resource_id,
            Booking.status != "cancelled",
            Booking.starts_at < ends_at,
            Booking.ends_at > starts_at,
        )
        .exists()
    )
    return await session.scalar(query)


async def get_for_day(session, resource_id: int, starts_at, ends_at):
    query = (
        select(Booking)
        .where(
            Booking.resource_id == resource_id,
            Booking.status != "cancelled",
            Booking.starts_at < ends_at,
            Booking.ends_at > starts_at,
        )
        .order_by(Booking.starts_at)
    )
    return (await session.scalars(query)).all()


async def get_booking_page(session, user_id: int, filters, sort_column, descending, limit, offset):
    query = select(Booking).where(Booking.user_id == user_id, *filters)
    if descending:
        query = query.order_by(sort_column.desc(), Booking.id.desc())
    else:
        query = query.order_by(sort_column, Booking.id)
    items = (await session.scalars(query.limit(limit).offset(offset))).all()
    total = await session.scalar(
        select(func.count()).select_from(Booking).where(Booking.user_id == user_id, *filters)
    )
    return items, total


async def cancel_old_pending(session, cutoff):
    await session.execute(
        update(Booking)
        .where(Booking.status == "pending", Booking.created_at <= cutoff)
        .values(status="cancelled")
    )
