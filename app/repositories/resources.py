from sqlalchemy import func, select

from app.models import Resource


async def get_resource(session, resource_id: int):
    return await session.get(Resource, resource_id)


async def get_resources(session, filters, limit: int, offset: int):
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
