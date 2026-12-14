from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import Settings
from app.errors import add_handlers
from app.routers import auth, resources
from app.services.auth import AuthService
from app.services.resources import ResourceService


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        engine = create_async_engine(settings.database_url, pool_pre_ping=True)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        app.state.auth = AuthService(sessions)
        app.state.resources = ResourceService(sessions)
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(title="Meeting Room Booking API", lifespan=lifespan)
    add_handlers(app)

    @app.get("/api/v1/health", operation_id="healthCheck")
    async def health():
        return {"status": "ok"}

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(resources.router, prefix="/api/v1")
    return app


app = create_app()
