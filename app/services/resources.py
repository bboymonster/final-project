from app.errors import Problem
from app.models import Resource
from app.repositories import resources
from app.services.auth import require_admin


async def find_resource(session, resource_id):
    resource = await resources.by_id(session, resource_id)
    if resource is None:
        raise Problem("NOT_FOUND", "Переговорка не найдена")
    return resource


def page_result(data, total, limit, offset):
    return {
        "data": data,
        "pagination": {"total": total, "limit": limit, "offset": offset, "has_more": offset + limit < total},
    }


class ResourceService:
    def __init__(self, sessions):
        self.sessions = sessions

    async def create(self, user, payload):
        require_admin(user)
        async with self.sessions.begin() as session:
            resource = Resource(**payload.model_dump())
            session.add(resource)
            await session.flush()
            return resource

    async def get(self, resource_id):
        async with self.sessions() as session:
            return await find_resource(session, resource_id)

    async def list(self, is_active, limit, offset):
        filters = [] if is_active is None else [Resource.is_active == is_active]
        async with self.sessions() as session:
            data, total = await resources.page(session, filters, limit, offset)
            return page_result(data, total, limit, offset)
