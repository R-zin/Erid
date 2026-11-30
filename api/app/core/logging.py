"""Request IDs and structured logging.

* Every HTTP request and WebSocket gets a request ID: the caller's
  ``X-Request-ID`` when it's a sane token (so a load balancer's or client's ID
  carries through), otherwise a fresh one. It is echoed in the response's
  ``X-Request-ID`` header, attached to every log record emitted while handling
  the request, and stored with audit events. Quote it in a bug report and the
  logs of every replica that touched the request can be grepped for it.
* ``ERID_LOG_FORMAT=json`` emits one JSON object per line (timestamp, level,
  logger, message, request_id, exception) for log pipelines (Loki, CloudWatch,
  Datadog, ELK). The default, ``text``, stays human-readable.
* One access-log line per HTTP request (``context_hub.access``) with method,
  route template, status, duration, client address and request ID. It logs
  the path without the query string, so credentials sent as ``?api_key=``
  never reach the logs; the API image turns uvicorn's own access log off in
  favour of this one.
"""

from __future__ import annotations

import contextvars
import json
import logging
import re
import uuid
from datetime import UTC, datetime

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.settings import settings

request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("erid_request_id", default=None)

_VALID_ID = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
access_logger = logging.getLogger("context_hub.access")


def current_request_id() -> str | None:
    return request_id_var.get()


def _incoming_id(scope: Scope) -> str:
    for name, value in scope.get("headers", []):
        if name == b"x-request-id":
            candidate = value.decode("latin-1").strip()
            if _VALID_ID.match(candidate):
                return candidate
            break
    return uuid.uuid4().hex


class RequestIdMiddleware:
    """Assign a request ID, expose it to logs, and echo it in the response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        rid = _incoming_id(scope)
        token = request_id_var.set(rid)
        scope.setdefault("state", {})["request_id"] = rid

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"]
                message["headers"] = headers + [(b"x-request-id", rid.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            request_id_var.reset(token)


class RequestIdFilter(logging.Filter):
    """Stamp ``record.request_id`` on every record (``-`` outside a request)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "request_id"):
            record.request_id = request_id_var.get() or "-"
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
        }
        for key in ("method", "route", "path", "status", "duration_ms", "client"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


TEXT_FORMAT = "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"
_configured = False


def configure_logging() -> None:
    """Install the request-ID filter and the chosen formatter (idempotent)."""
    global _configured
    if _configured:
        return
    _configured = True
    handler = logging.StreamHandler()
    handler.addFilter(RequestIdFilter())
    if settings.log_format == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter(TEXT_FORMAT))
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    for name in ("context_hub", "uvicorn.error"):
        log = logging.getLogger(name)
        log.handlers = [handler]
        log.setLevel(level)
        log.propagate = False


def log_access(scope: Scope, route: str, status: int, seconds: float) -> None:
    if not settings.access_log:
        return
    client = scope.get("client")
    access_logger.info(
        "%s %s -> %d in %.1fms",
        scope.get("method", "GET"),
        scope.get("path", ""),
        status,
        seconds * 1000,
        extra={
            "method": scope.get("method", "GET"),
            "route": route,
            "path": scope.get("path", ""),
            "status": status,
            "duration_ms": round(seconds * 1000, 1),
            "client": client[0] if client else None,
        },
    )
