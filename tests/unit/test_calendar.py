from datetime import date

import httpx
import pytest

from app.services.calendar import WorkCalendar


@pytest.mark.asyncio
async def test_calendar_saves_successful_answer():
    calls = 0

    async def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(200, text="0")

    async with httpx.AsyncClient(
        base_url="http://calendar.test/",
        transport=httpx.MockTransport(handler),
    ) as client:
        calendar = WorkCalendar(client)
        first = await calendar.is_workday(date(2027, 1, 4))
        second = await calendar.is_workday(date(2027, 1, 4))

    assert first == (True, False)
    assert second == (True, False)
    assert calls == 1


@pytest.mark.asyncio
async def test_calendar_uses_and_caches_fallback_after_server_error():
    calls = 0

    async def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(500, text="calendar error")

    async with httpx.AsyncClient(
        base_url="http://calendar.test/",
        transport=httpx.MockTransport(handler),
    ) as client:
        calendar = WorkCalendar(client)
        first = await calendar.is_workday(date(2027, 1, 4))
        second = await calendar.is_workday(date(2027, 1, 4))

    assert first == (True, True)
    assert second == (True, True)
    assert calls == 3


@pytest.mark.asyncio
async def test_calendar_does_not_retry_client_error():
    calls = 0

    async def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(404)

    async with httpx.AsyncClient(
        base_url="http://calendar.test/",
        transport=httpx.MockTransport(handler),
    ) as client:
        calendar = WorkCalendar(client)
        result = await calendar.is_workday(date(2027, 1, 4))

    assert result == (True, True)
    assert calls == 1
