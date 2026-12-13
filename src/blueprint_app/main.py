from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated, Any

import psycopg
import redis
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("blueprint.app")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS items (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", extra="ignore")

    database_url: str = "postgresql://blueprint:blueprint@localhost:5432/blueprint"
    redis_url: str = "redis://localhost:6379/0"
    secret: str = "lab-only-secret"
    initialize_schema: bool = True


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class ItemOut(BaseModel):
    id: int
    name: str
    created_at: datetime


class HealthOut(BaseModel):
    status: str
    database: str
    redis: str


def settings_from_env() -> Settings:
    return Settings()


def get_conn() -> Iterator[psycopg.Connection]:
    settings = settings_from_env()
    with psycopg.connect(settings.database_url, connect_timeout=5) as conn:
        yield conn


def get_cache() -> Iterator[redis.Redis]:
    settings = settings_from_env()
    client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=5)
    try:
        yield client
    finally:
        client.close()


def ensure_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA_SQL)
    conn.commit()


def _json_item(row: Any) -> ItemOut:
    return ItemOut(id=row[0], name=row[1], created_at=row[2])


def create_app(
    settings: Settings | None = None,
    *,
    initialize_schema: bool | None = None,
) -> FastAPI:
    settings = settings or settings_from_env()
    should_initialize = (
        settings.initialize_schema if initialize_schema is None else initialize_schema
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if should_initialize:
            for attempt in range(1, 31):
                try:
                    with psycopg.connect(settings.database_url, connect_timeout=2) as conn:
                        ensure_schema(conn)
                    logger.info("database schema ready")
                    break
                except Exception as exc:  # pragma: no cover - integration path
                    logger.warning("database not ready (attempt %s): %s", attempt, exc)
                    await asyncio.sleep(2)
        yield

    app = FastAPI(
        title="k8s-terraform-blueprint demo",
        version="0.1.0",
        description="FastAPI + PostgreSQL + Redis for the kind/Helm lab.",
        lifespan=lifespan,
    )
    app.state.settings = settings

    @app.get("/health", response_model=HealthOut)
    def health(
        conn: Annotated[psycopg.Connection, Depends(get_conn)],
        cache: Annotated[redis.Redis, Depends(get_cache)],
    ) -> HealthOut:
        try:
            conn.execute("SELECT 1").fetchone()
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"database unavailable: {exc}",
            ) from exc
        try:
            cache.ping()
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"redis unavailable: {exc}",
            ) from exc
        return HealthOut(status="ok", database="ok", redis="ok")

    @app.post("/items", response_model=ItemOut, status_code=status.HTTP_201_CREATED)
    def create_item(
        item: ItemIn,
        conn: Annotated[psycopg.Connection, Depends(get_conn)],
    ) -> ItemOut:
        ensure_schema(conn)
        row = conn.execute(
            "INSERT INTO items (name) VALUES (%s) RETURNING id, name, created_at",
            (item.name,),
        ).fetchone()
        conn.commit()
        return _json_item(row)

    @app.get("/items", response_model=list[ItemOut])
    def list_items(
        conn: Annotated[psycopg.Connection, Depends(get_conn)],
    ) -> list[ItemOut]:
        ensure_schema(conn)
        rows = conn.execute(
            "SELECT id, name, created_at FROM items ORDER BY id DESC LIMIT 50"
        ).fetchall()
        return [_json_item(row) for row in rows]

    @app.get("/items/{item_id}", response_model=ItemOut)
    def get_item(
        item_id: int,
        conn: Annotated[psycopg.Connection, Depends(get_conn)],
    ) -> ItemOut:
        ensure_schema(conn)
        row = conn.execute(
            "SELECT id, name, created_at FROM items WHERE id = %s",
            (item_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="item not found")
        return _json_item(row)

    @app.post("/cache")
    def cache_roundtrip(
        cache: Annotated[redis.Redis, Depends(get_cache)],
    ) -> dict[str, str]:
        key = f"smoke:{uuid.uuid4().hex}"
        cache.set(key, "ok", ex=60)
        value = cache.get(key)
        return {"key": key, "value": value.decode() if isinstance(value, bytes) else str(value)}

    @app.get("/cache/ping")
    def cache_ping(
        cache: Annotated[redis.Redis, Depends(get_cache)],
    ) -> dict[str, Any]:
        started = time.perf_counter()
        pong = cache.ping()
        return {"pong": bool(pong), "latency_ms": round((time.perf_counter() - started) * 1000, 3)}

    return app
