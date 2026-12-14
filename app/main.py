import asyncio
from contextlib import asynccontextmanager, suppress

import httpx

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import Settings
from app.errors import add_handlers
from app.routers import auth, bookings, resources
from app.services.auth import AuthService
from app.services.bookings import BookingService
from app.services.calendar import Calendar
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
            timeout = httpx.Timeout(0.7, connect=0.4)
            async with httpx.AsyncClient(base_url=settings.calendar_base_url, timeout=timeout) as client:
                app.state.bookings = BookingService(sessions, Calendar(client))
                expiration = asyncio.create_task(app.state.bookings.expiration_loop(settings.expiration_interval))
                try:
                    yield
                finally:
                    expiration.cancel()
                    with suppress(asyncio.CancelledError):
                        await expiration
        finally:
            await engine.dispose()

    app = FastAPI(title="Meeting Room Booking API", lifespan=lifespan)
    add_handlers(app)

    @app.get("/api/v1/health", operation_id="healthCheck")
    async def health():
        return {"status": "ok"}

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(resources.router, prefix="/api/v1")
    app.include_router(bookings.router, prefix="/api/v1")
    return app


app = create_app()
