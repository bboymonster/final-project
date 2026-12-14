from sqlalchemy import func, select

from app.models import Resource


async def by_id(session, resource_id):
    return await session.get(Resource, resource_id)


async def page(session, filters, limit, offset):
    query = select(Resource).where(*filters).order_by(Resource.id).limit(limit).offset(offset)
    data = (await session.scalars(query)).all()
    total = await session.scalar(select(func.count()).select_from(Resource).where(*filters))
    return data, total
