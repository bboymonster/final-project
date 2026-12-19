from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.models import Equipment, Resource


async def add_equipment(session, resource_id: int, kind: str):
    # Если такой вид оборудования уже есть, запись не добавляется.
    statement = insert(Equipment).values(resource_id=resource_id, kind=kind)
    statement = statement.on_conflict_do_nothing(constraint="uq_equipment_room_kind")
    statement = statement.returning(Equipment)
    return await session.scalar(statement)


async def get_equipment(session, equipment_id: int):
    return await session.get(Equipment, equipment_id)


async def list_room_equipment(session, resource_id: int):
    query = select(Equipment).where(Equipment.resource_id == resource_id).order_by(Equipment.id)
    return (await session.scalars(query)).all()


async def list_rooms_with_kind(session, kind: str, limit: int, offset: int):
    room_ids = select(Equipment.resource_id).where(Equipment.kind == kind)
    filters = [Resource.id.in_(room_ids)]
    query = (
        select(Resource)
        .where(*filters)
        .order_by(Resource.id)
        .limit(limit)
        .offset(offset)
    )
    items = (await session.scalars(query)).all()
    total = await session.scalar(
        select(func.count()).select_from(Resource).where(*filters)
    )
    return items, total
