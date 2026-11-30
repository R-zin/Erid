"""Request IDs, structured logs and the access log."""

import json
import logging

import pytest
from app.core import logging as erid_logging
from app.core.settings import settings
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []
        self.addFilter(erid_logging.RequestIdFilter())

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def access_records():
    handler = _Capture()
    erid_logging.access_logger.addHandler(handler)
    saved = settings.access_log
    object.__setattr__(settings, "access_log", True)
    yield handler.records
    erid_logging.access_logger.removeHandler(handler)
    object.__setattr__(settings, "access_log", saved)


async def test_every_response_carries_a_request_id(client: AsyncClient):
    r = await client.get("/health")
    rid = r.headers["x-request-id"]
    assert len(rid) == 32 and int(rid, 16) >= 0


async def test_a_sane_incoming_request_id_is_kept(client: AsyncClient):
    r = await client.get("/health", headers={"X-Request-ID": "lb-7f3a.42:trace"})
    assert r.headers["x-request-id"] == "lb-7f3a.42:trace"


@pytest.mark.parametrize("bad", ["has space", "x" * 200, "evil\r\nheader", ""])
async def test_unsafe_incoming_ids_are_replaced(client: AsyncClient, bad):
    r = await client.get("/health", headers={"X-Request-ID": bad})
    assert r.headers["x-request-id"] != bad and len(r.headers["x-request-id"]) == 32


async def test_audit_events_record_the_request_id(client: AsyncClient):
    r = await client.post("/api/workspaces", params={"slug": "rid-audit"}, headers={"X-Request-ID": "req-audit-1"})
    key = r.json()["api_key"]
    trail = (await client.get("/api/workspaces/rid-audit/audit", headers={"X-API-Key": key})).json()
    assert trail[0]["detail"]["request_id"] == "req-audit-1"


async def test_access_log_has_route_status_and_id_but_never_the_query(client: AsyncClient, authed, access_records):
    slug, headers = authed
    await client.get(
        f"/api/workspaces/{slug}/tasks",
        params={"api_key": headers["X-API-Key"]},
        headers={"X-Request-ID": "acc-1"},
    )
    record = next(r for r in access_records if r.request_id == "acc-1")
    assert record.status == 200
    assert record.route == "/api/workspaces/{slug}/tasks"
    line = record.getMessage() + json.dumps(record.__dict__, default=str)
    assert headers["X-API-Key"] not in line and "api_key" not in line


async def test_probes_are_not_access_logged(client: AsyncClient, access_records):
    await client.get("/health")
    await client.get("/ready")
    assert not [r for r in access_records if r.path in ("/health", "/ready")]


def test_json_formatter_emits_one_parseable_object():
    record = logging.LogRecord("context_hub.x", logging.ERROR, "", 0, "boom %s", ("now",), None)
    record.request_id = "abc"
    record.status = 500
    try:
        raise ValueError("bad")
    except ValueError:
        import sys

        record.exc_info = sys.exc_info()
    out = json.loads(erid_logging.JsonFormatter().format(record))
    assert out["message"] == "boom now" and out["level"] == "error" and out["request_id"] == "abc"
    assert out["status"] == 500 and "ValueError: bad" in out["exception"]
