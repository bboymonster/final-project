from app.errors import AppError
from app.models import Resource
from app.repositories import resources
from app.services.auth import check_admin


def make_page(items, total: int, limit: int, offset: int):
    return {
        "data": items,
        "pagination": {
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + limit < total,
        },
    }


class ResourceService:
    def __init__(self, sessions):
        self.sessions = sessions

    async def create(self, user, payload):
        check_admin(user)
        async with self.sessions.begin() as session:
            room = Resource(**payload.model_dump())
            session.add(room)
            await session.flush()
            return room

    async def get(self, resource_id: int):
        async with self.sessions() as session:
            room = await resources.get_resource(session, resource_id)
            if room is None:
                raise AppError("NOT_FOUND", "Переговорка не найдена")
            return room

    async def list(self, is_active, limit: int, offset: int):
        filters = []
        if is_active is not None:
            filters.append(Resource.is_active == is_active)
        async with self.sessions() as session:
            items, total = await resources.get_resources(session, filters, limit, offset)
            return make_page(items, total, limit, offset)
