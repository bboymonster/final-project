from app.errors import Problem
from app.repositories import equipment
from app.services.auth import require_admin
from app.services.resources import find_resource, page_result


class EquipmentService:
    def __init__(self, sessions):
        self.sessions = sessions

    async def create(self, user, resource_id, kind):
        require_admin(user)
        async with self.sessions.begin() as session:
            room = await find_resource(session, resource_id)
            if not room.is_active:
                raise Problem("RESOURCE_INACTIVE", "В выключенную переговорку нельзя добавлять оборудование")
            item = await equipment.add(session, room.id, kind)
            if item is None:
                raise Problem("EQUIPMENT_EXISTS", "В этой переговорке уже есть такое оборудование")
            return item

    async def get(self, equipment_id):
        async with self.sessions() as session:
            item = await equipment.by_id(session, equipment_id)
            if item is None:
                raise Problem("NOT_FOUND", "Оборудование не найдено")
            return item

    async def list(self, resource_id):
        async with self.sessions() as session:
            await find_resource(session, resource_id)
            return {"data": await equipment.in_room(session, resource_id)}

    async def rooms(self, kind, limit, offset):
        async with self.sessions() as session:
            data, total = await equipment.rooms_with_kind(session, kind, limit, offset)
            return page_result(data, total, limit, offset)
