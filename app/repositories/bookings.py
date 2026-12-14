from sqlalchemy import func, select, update

from app.models import Booking, User


async def lock_user(session, user_id):
    await session.scalar(select(User.id).where(User.id == user_id).with_for_update(key_share=True))


async def by_key(session, user_id, key):
    query = select(Booking).where(Booking.user_id == user_id, Booking.idempotency_key == key)
    return await session.scalar(query)


async def by_id(session, booking_id, lock=False):
    query = select(Booking).where(Booking.id == booking_id)
    if lock:
        query = query.with_for_update()
    return await session.scalar(query)


async def count_active(session, user_id, now):
    query = select(func.count()).select_from(Booking).where(
        Booking.user_id == user_id,
        Booking.status != "cancelled",
        Booking.ends_at > now,
    )
    return await session.scalar(query)


def occupied_query(resource_id, start, end):
    return select(Booking).where(
        Booking.resource_id == resource_id,
        Booking.status != "cancelled",
        Booking.starts_at < end,
        start < Booking.ends_at,
    )


async def has_overlap(session, resource_id, start, end):
    return await session.scalar(select(occupied_query(resource_id, start, end).exists()))


async def occupied(session, resource_id, start, end):
    query = occupied_query(resource_id, start, end).order_by(Booking.starts_at)
    return (await session.scalars(query)).all()


async def page(session, user_id, filters, order, limit, offset):
    where = (Booking.user_id == user_id, *filters)
    query = select(Booking).where(*where).order_by(*order).limit(limit).offset(offset)
    data = (await session.scalars(query)).all()
    total = await session.scalar(select(func.count()).select_from(Booking).where(*where))
    return data, total


async def expire(session, cutoff):
    await session.execute(
        update(Booking)
        .where(Booking.status == "pending", Booking.created_at <= cutoff)
        .values(status="cancelled")
    )
