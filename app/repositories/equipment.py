from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.models import Equipment, Resource
from app.repositories import resources


async def add(session, resource_id, kind):
    statement = insert(Equipment).values(resource_id=resource_id, kind=kind)
    statement = statement.on_conflict_do_nothing(constraint="uq_equipment_room_kind")
    return await session.scalar(statement.returning(Equipment))


async def by_id(session, equipment_id):
    return await session.get(Equipment, equipment_id)


async def in_room(session, resource_id):
    query = select(Equipment).where(Equipment.resource_id == resource_id).order_by(Equipment.id)
    return (await session.scalars(query)).all()


async def rooms_with_kind(session, kind, limit, offset):
    matching = select(Equipment.resource_id).where(Equipment.kind == kind)
    return await resources.page(session, [Resource.id.in_(matching)], limit, offset)
