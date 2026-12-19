import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import httpx
import yaml
from fastapi import FastAPI

from app.config import Settings
from app.database import make_database
from app.errors import add_error_handlers
from app.routers import auth, bookings, equipment, resources
from app.services.auth import AuthService
from app.services.bookings import BookingService
from app.services.calendar import WorkCalendar
from app.services.equipment import EquipmentService
from app.services.resources import ResourceService


def load_openapi_file():
    file_path = Path(__file__).resolve().parent.parent / "openapi.yaml"
    with file_path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def create_app(settings: Settings | None = None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine, sessions = make_database(settings.database_url)
        timeout = httpx.Timeout(1.2, connect=0.5)

        async with httpx.AsyncClient(
            base_url=settings.calendar_base_url.rstrip("/") + "/",
            timeout=timeout,
        ) as calendar_client:
            calendar = WorkCalendar(calendar_client)

            app.state.auth_service = AuthService(sessions)
            app.state.resource_service = ResourceService(sessions)
            app.state.equipment_service = EquipmentService(sessions)
            app.state.booking_service = BookingService(sessions, calendar)

            expiration_task = asyncio.create_task(
                app.state.booking_service.expiration_loop(settings.expiration_interval)
            )
            try:
                yield
            finally:
                expiration_task.cancel()
                with suppress(asyncio.CancelledError):
                    await expiration_task
                await engine.dispose()

    app = FastAPI(title="Meeting Room Booking API", lifespan=lifespan)
    app.openapi = load_openapi_file
    add_error_handlers(app)

    @app.get("/api/v1/health", operation_id="healthCheck")
    async def health():
        return {"status": "ok"}

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(resources.router, prefix="/api/v1")
    app.include_router(bookings.router, prefix="/api/v1")
    app.include_router(equipment.router, prefix="/api/v1")
    return app


app = create_app()
