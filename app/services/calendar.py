import asyncio
import random
from collections import defaultdict
from datetime import date

import httpx


class Calendar:
    def __init__(self, client: httpx.AsyncClient):
        self.client = client
        self.days: dict[date, bool] = {}
        self.locks: dict[date, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def workday(self, day: date) -> tuple[bool, bool]:
        if day in self.days:
            return self.days[day], False

        async with self.locks[day]:
            if day in self.days:
                return self.days[day], False

            for attempt in range(3):
                try:
                    response = await self.client.get(day.strftime("%Y%m%d"))
                except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
                    pass
                else:
                    if response.is_success and response.text.strip() in {"0", "1"}:
                        working = response.text.strip() == "0"
                        self.days[day] = working
                        return working, False
                    if response.status_code < 500:
                        break
                if attempt < 2:
                    await asyncio.sleep(0.1 * 2**attempt + random.uniform(0, 0.05))

        return day.weekday() < 5, True
