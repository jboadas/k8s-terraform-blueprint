#!/usr/bin/env python3
"""Smoke test the deployed service: health, Postgres roundtrip and Redis."""

from __future__ import annotations

import argparse
import sys
import uuid

import requests


def fail(message: str) -> int:
    print(f"FAIL: {message}", file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8080",
        help="Base URL of the service (default: %(default)s)",
    )
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    health = requests.get(f"{base}/health", timeout=10)
    if health.status_code != 200:
        return fail(f"/health returned {health.status_code}: {health.text}")
    print("health:", health.json())

    name = f"smoke-{uuid.uuid4().hex[:8]}"
    created = requests.post(f"{base}/items", json={"name": name}, timeout=10)
    if created.status_code != 201:
        return fail(f"POST /items returned {created.status_code}: {created.text}")
    item = created.json()
    print("created:", item)

    fetched = requests.get(f"{base}/items/{item['id']}", timeout=10)
    if fetched.status_code != 200 or fetched.json()["name"] != name:
        return fail(f"GET /items/{item['id']} did not return the created row")

    cache = requests.post(f"{base}/cache", timeout=10)
    if cache.status_code != 200 or cache.json().get("value") != "ok":
        return fail(f"Redis roundtrip failed: {cache.text}")
    print("cache:", cache.json())

    print("smoke OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
