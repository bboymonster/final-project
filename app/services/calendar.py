import asyncio
import random
from datetime import date

import httpx


class WorkCalendar:
    def __init__(self, client: httpx.AsyncClient):
        self.client = client
        self.cache: dict[date, tuple[bool, bool]] = {}
        self.lock = asyncio.Lock()

    async def is_workday(self, day: date) -> tuple[bool, bool]:
        """Возвращает (рабочий день, использовался ли запасной вариант)."""
        if day in self.cache:
            return self.cache[day]

        # Не отправляем несколько одинаковых запросов, если брони создаются
        # одновременно на одну и ту же дату.
        async with self.lock:
            if day in self.cache:
                return self.cache[day]

            for attempt in range(3):
                try:
                    response = await self.client.get(day.strftime("%Y%m%d"))
                except httpx.TransportError:
                    response = None

                if response is not None:
                    if response.status_code < 500:
                        if response.status_code == 200 and response.text.strip() in {"0", "1"}:
                            result = response.text.strip() == "0"
                            self.cache[day] = (result, False)
                            return result, False
                        # На 4xx или некорректный ответ повторять запрос нет смысла.
                        break

                if attempt < 2:
                    pause = 0.15 * (2 ** attempt) + random.uniform(0, 0.05)
                    await asyncio.sleep(pause)

            # Запоминаем запасной результат тоже, чтобы при сбое не отправлять
            # одинаковые запросы на одну дату снова и снова.
            result = (day.weekday() < 5, True)
            self.cache[day] = result
            return result
