import asyncio

from sqlalchemy import select

from app.config import Settings
from app.database import make_database
from app.models import Resource, User
from app.services.auth import make_password_hash


DEMO_USERS = [
    ("alice", "alice-secret", "employee"),
    ("bob", "bob-secret", "employee"),
    ("admin", "admin-secret", "admin"),
]


async def seed():
    settings = Settings()
    engine, sessions = make_database(settings.database_url)
    async with sessions.begin() as session:
        for username, password, role in DEMO_USERS:
            existing = await session.scalar(
                select(User).where(User.username == username)
            )
            if existing is None:
                session.add(
                    User(
                        username=username,
                        password_hash=make_password_hash(password),
                        role=role,
                    )
                )

        # Пара комнат нужна, чтобы после запуска было с чем работать в Swagger.
        room_count = await session.scalar(select(Resource.id).limit(1))
        if room_count is None:
            session.add_all(
                [
                    Resource(name="Малая переговорка", capacity=4, is_active=True),
                    Resource(name="Большая переговорка", capacity=10, is_active=True),
                ]
            )
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
