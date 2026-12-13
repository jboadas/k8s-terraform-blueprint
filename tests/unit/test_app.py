from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from blueprint_app.main import Settings, create_app, get_cache, get_conn

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)


class FakeCursor:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def fetchone(self) -> Any:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[Any]:
        return self._rows


class FakeConn:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.items: list[tuple[int, str, datetime]] = []
        self.commits = 0
        self.executed: list[str] = []

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> FakeCursor:
        if self.fail:
            raise RuntimeError("database down")
        self.executed.append(sql)
        if sql.strip() == "SELECT 1":
            return FakeCursor([(1,)])
        if "INSERT INTO items" in sql:
            row = (len(self.items) + 1, params[0], NOW)
            self.items.append(row)
            return FakeCursor([row])
        if "SELECT id, name, created_at FROM items ORDER BY" in sql:
            return FakeCursor(list(reversed(self.items)))
        if "WHERE id = %s" in sql:
            item_id = params[0]
            return FakeCursor([row for row in self.items if row[0] == item_id])
        return FakeCursor([])

    def commit(self) -> None:
        self.commits += 1

    def close(self) -> None:
        pass


class FakeCache:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.values: dict[str, bytes] = {}

    def ping(self) -> bool:
        if self.fail:
            raise RuntimeError("redis down")
        return True

    def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self.values[key] = value.encode()
        return True

    def get(self, key: str) -> bytes | None:
        return self.values.get(key)

    def close(self) -> None:
        pass


def build_client(*, db_fail: bool = False, cache_fail: bool = False):
    app = create_app(Settings(), initialize_schema=False)
    conn = FakeConn(fail=db_fail)
    cache = FakeCache(fail=cache_fail)
    app.dependency_overrides[get_conn] = lambda: conn
    app.dependency_overrides[get_cache] = lambda: cache
    return TestClient(app), conn, cache


def test_health_ok() -> None:
    client, _, _ = build_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "redis": "ok"}


def test_health_reports_database_failure() -> None:
    client, _, _ = build_client(db_fail=True)
    response = client.get("/health")
    assert response.status_code == 503
    assert "database unavailable" in response.json()["detail"]


def test_health_reports_redis_failure() -> None:
    client, _, _ = build_client(cache_fail=True)
    response = client.get("/health")
    assert response.status_code == 503
    assert "redis unavailable" in response.json()["detail"]


def test_create_and_list_items() -> None:
    client, conn, _ = build_client()
    created = client.post("/items", json={"name": "smoke-item"})
    assert created.status_code == 201
    assert created.json()["name"] == "smoke-item"
    assert created.json()["id"] == 1
    assert conn.commits >= 1

    listing = client.get("/items")
    assert listing.status_code == 200
    assert listing.json()[0]["name"] == "smoke-item"


def test_get_item_and_not_found() -> None:
    client, _, _ = build_client()
    created = client.post("/items", json={"name": "one"}).json()
    fetched = client.get(f"/items/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "one"
    assert client.get("/items/999").status_code == 404


def test_cache_roundtrip_and_ping() -> None:
    client, _, _ = build_client()
    response = client.post("/cache")
    assert response.status_code == 200
    assert response.json()["value"] == "ok"
    assert client.get("/cache/ping").json()["pong"] is True


def test_settings_defaults() -> None:
    settings = Settings()
    assert settings.initialize_schema is True
    assert settings.database_url.startswith("postgresql://")
    assert settings.redis_url.startswith("redis://")


@pytest.mark.parametrize("name", ["", "x" * 121])
def test_item_name_is_validated(name: str) -> None:
    client, _, _ = build_client()
    assert client.post("/items", json={"name": name}).status_code == 422
