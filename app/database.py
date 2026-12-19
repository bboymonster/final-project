from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def make_database(database_url: str):
    engine = create_async_engine(database_url, pool_pre_ping=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    return engine, sessions
