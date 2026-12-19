from app.errors import AppError
from app.repositories import equipment, resources
from app.services.auth import check_admin
from app.services.resources import make_page


class EquipmentService:
    def __init__(self, sessions):
        self.sessions = sessions

    async def create(self, user, resource_id: int, kind: str):
        check_admin(user)
        async with self.sessions.begin() as session:
            room = await resources.get_resource(session, resource_id)
            if room is None:
                raise AppError("NOT_FOUND", "Переговорка не найдена")
            if not room.is_active:
                raise AppError("RESOURCE_INACTIVE", "Нельзя добавлять оборудование в неактивную переговорку")

            item = await equipment.add_equipment(session, resource_id, kind)
            if item is None:
                raise AppError("EQUIPMENT_EXISTS", "Такое оборудование уже добавлено")
            return item

    async def get(self, equipment_id: int):
        async with self.sessions() as session:
            item = await equipment.get_equipment(session, equipment_id)
            if item is None:
                raise AppError("NOT_FOUND", "Оборудование не найдено")
            return item

    async def list_for_room(self, resource_id: int):
        async with self.sessions() as session:
            room = await resources.get_resource(session, resource_id)
            if room is None:
                raise AppError("NOT_FOUND", "Переговорка не найдена")
            items = await equipment.list_room_equipment(session, resource_id)
            return {"data": items}

    async def rooms_with_kind(self, kind: str, limit: int, offset: int):
        async with self.sessions() as session:
            items, total = await equipment.list_rooms_with_kind(
                session, kind, limit, offset
            )
            return make_page(items, total, limit, offset)
