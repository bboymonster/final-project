FROM python:3.12.12-slim-bookworm AS build
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.12.12-slim-bookworm
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN groupadd -r booking && useradd --no-log-init -r -g booking booking
COPY --from=build /opt/venv /opt/venv
COPY app ./app
COPY migrations ./migrations
COPY stub_calendar ./stub_calendar
COPY alembic.ini openapi.yaml start.sh ./
USER booking
EXPOSE 8000
ENTRYPOINT ["/bin/sh", "/app/start.sh"]
