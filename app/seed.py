import asyncio

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import Settings
from app.models import User
from app.services.auth import hash_password


async def main():
    engine = create_async_engine(Settings().database_url)
    sessions = async_sessionmaker(engine)
    try:
        async with sessions.begin() as session:
            for username in ("alice", "bob", "admin"):
                password_hash = await asyncio.to_thread(hash_password, f"{username}-secret")
                statement = insert(User).values(
                    username=username,
                    password_hash=password_hash,
                    role="admin" if username == "admin" else "employee",
                )
                await session.execute(statement.on_conflict_do_nothing(index_elements=["username"]))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
