"""Workspace authentication and per-action authorization.

A request resolves to a :class:`Principal`, which may act on a resource only if
it holds the matching :class:`Permission`. Four credential shapes are accepted
(highest precedence first — a bearer JWT, then ``X-API-Key``/``?api_key=``):

- **legacy workspace key** — the shared workspace key (only its SHA-256 is
  stored, in ``workspaces.api_key_hash``). Maps to ``owner``
  (full access) so existing deployments keep working.
- **actor key** — a per-actor API key (``actors.key_hash`` holds only its
  SHA-256). Resolves to that actor's role + grants.
- **JWT bearer** — an Ed25519 token from ``POST /workspaces/{slug}/token`` (or
  OAuth login), resolved back to its actor **by id** (``sub`` is the actor's
  UUID); a legacy-key token has ``sub`` = the workspace slug and role owner.
- **open** — a workspace with no key at all: read/write fully open (back-compat).
  Only when ``settings.allow_open_workspaces`` is on (the default); see
  :func:`_resolve_workspace`.

Authorization is fine-grained: each route declares the action it requires via
:func:`require_action`.
"""

import re
import secrets
import uuid
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from enum import Enum
from typing import Any

from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader, APIKeyQuery, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core import ratelimit
from app.core.keys import hash_api_key, key_matches
from app.core.settings import settings
from app.core.tokens import key_fingerprint, verify_token
from app.db.session import get_db
from app.models.models import ROLE_GRANTS, Actor, ActorRole, Permission, Workspace
from app.schemas.schemas import SLUG_PATTERN
from app.services.workspaces import get_or_create_workspace, get_workspace_by_slug

_SLUG_RE = re.compile(SLUG_PATTERN)


def is_valid_slug(slug: str | None) -> bool:
    """True for a slug that could have been provisioned (see ``SLUG_PATTERN``)."""
    return bool(slug) and _SLUG_RE.fullmatch(slug) is not None


# auto_error=False so we can return a precise 401/403 ourselves and so WS
# connections (which can't set headers easily) can pass the key as a query param.
_header_scheme = APIKeyHeader(name=settings.api_key_header, auto_error=False)
_query_scheme = APIKeyQuery(name="api_key", auto_error=False)
_bearer_scheme = HTTPBearer(auto_error=False)


class PrincipalKind(str, Enum):
    legacy_key = "legacy_key"
    actor = "actor"
    open = "open"


@dataclass
class Principal:
    """An authenticated (or open) identity with a set of permissions."""

    kind: PrincipalKind
    workspace: Workspace
    role: ActorRole | None
    permissions: frozenset[Permission]
    actor_name: str | None = None

    def has(self, permission: Permission) -> bool:
        return Permission.owner in self.permissions or permission in self.permissions


_admin_token_header = APIKeyHeader(name="X-Admin-Token", auto_error=False)


def is_operator(token: str | None) -> bool:
    """True when ``token`` matches the configured ``ERID_ADMIN_TOKEN``."""
    expected = settings.admin_token
    return bool(expected) and bool(token) and secrets.compare_digest(token.encode(), expected.encode())


async def require_operator_if_configured(token: str | None = Security(_admin_token_header)) -> None:
    """Gate an operator-only route behind ``X-Admin-Token`` when one is configured.

    With no ``ERID_ADMIN_TOKEN`` set the route stays open (zero-config local dev).
    """
    if settings.admin_token and not is_operator(token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Admin token required")


async def operator_token(token: str | None = Security(_admin_token_header)) -> str | None:
    """Expose the raw ``X-Admin-Token`` header to a route that checks it itself."""
    return token


def _permissions_for(role: ActorRole, grants: frozenset[Permission]) -> frozenset[Permission]:
    """Resolve effective permissions: role defaults + explicit grants.

    The ``owner`` role implies every permission; we store a marker rather than
    enumerating them so ``has()`` short-circuits.
    """
    if role == ActorRole.owner:
        return frozenset({Permission.owner})
    return ROLE_GRANTS[role] | grants


async def _find_actor_by_key(db: AsyncSession, workspace: Workspace, raw: str) -> Actor | None:
    digest = hash_api_key(raw)
    result = await db.execute(
        select(Actor)
        .options(selectinload(Actor.grants))
        .where(Actor.workspace_id == workspace.id, Actor.key_hash == digest, Actor.active.is_(True))
    )
    actor = result.scalars().first()
    # Constant-time comparison to avoid leaking valid hashes via timing.
    if actor is not None and secrets.compare_digest(actor.key_hash or "", digest):
        return actor
    return None


async def _find_actor_by_id(db: AsyncSession, workspace: Workspace, actor_id: uuid.UUID) -> Actor | None:
    result = await db.execute(
        select(Actor)
        .options(selectinload(Actor.grants))
        .where(Actor.workspace_id == workspace.id, Actor.id == actor_id, Actor.active.is_(True))
    )
    return result.scalars().first()


def _actor_id_from_sub(sub: object) -> uuid.UUID | None:
    """Parse an actor token's ``sub`` (the actor's UUID); ``None`` if it isn't one."""
    if not isinstance(sub, str):
        return None
    try:
        return uuid.UUID(sub)
    except ValueError:
        return None


async def _actor_principal(actor: Actor, workspace: Workspace) -> Principal:
    grants = frozenset(g.permission for g in actor.grants)
    return Principal(
        kind=PrincipalKind.actor,
        workspace=workspace,
        role=actor.role,
        permissions=_permissions_for(actor.role, grants),
        actor_name=actor.name,
    )


async def resolve_credentials(
    db: AsyncSession,
    workspace: Workspace,
    *,
    key: str | None,
    bearer: str | None,
) -> Principal | None:
    """Resolve presented credentials to a Principal, or ``None`` if they do not
    authenticate at all. Bearer JWT takes precedence over a raw key."""
    if key_matches(key, workspace.api_key_hash):
        # Legacy workspace key → full access (owner). Keeps old clients working.
        return Principal(
            kind=PrincipalKind.legacy_key,
            workspace=workspace,
            role=ActorRole.owner,
            permissions=frozenset({Permission.owner}),
        )

    if bearer:
        claims = verify_token(bearer)
        # ``wid`` pins a token to this workspace *instance*: a token minted for
        # a deleted workspace must not work on a new one that reuses the slug.
        # (Actor tokens issued before ``wid`` existed still resolve by actor id,
        # which already can't match an actor of a different workspace.)
        wid = claims.get("wid") if claims else None
        if claims and claims.get("workspace") == workspace.slug and wid in (None, str(workspace.id)):
            # Actor tokens carry the actor's *id* as ``sub`` and resolve by id
            # within this workspace, so a name collision (or a name reused
            # after an actor is deleted) can never alias a different actor.
            # Role and grants come from the DB row, not the token.
            actor_id = _actor_id_from_sub(claims["sub"])
            if actor_id is not None:
                actor = await _find_actor_by_id(db, workspace, actor_id)
                # A token exchanged from an actor key carries that key's
                # fingerprint: rotating the key revokes it. (OAuth tokens, and
                # tokens issued before fingerprints existed, carry none.)
                kfp = claims.get("kfp")
                if actor is not None and (
                    kfp is None or secrets.compare_digest(str(kfp), key_fingerprint(actor.key_hash) or "")
                ):
                    return await _actor_principal(actor, workspace)
            elif (
                claims.get("role") == ActorRole.owner.value
                and claims["sub"] == workspace.slug
                and wid is not None
                and claims.get("kfp") is not None
                and secrets.compare_digest(str(claims["kfp"]), key_fingerprint(workspace.api_key_hash) or "")
            ):
                # Token minted from the legacy workspace key acts as owner, but
                # only while that key is still the workspace's key: rotating it
                # (or deleting the workspace) kills every token minted from it.
                return Principal(
                    kind=PrincipalKind.legacy_key,
                    workspace=workspace,
                    role=ActorRole.owner,
                    permissions=frozenset({Permission.owner}),
                    actor_name=claims["sub"],
                )
        # A presented-but-invalid bearer is an auth failure, not an open request.
        return None

    if key:
        actor = await _find_actor_by_key(db, workspace, key)
        if actor is not None:
            return await _actor_principal(actor, workspace)
    return None


async def _resolve_workspace(db: AsyncSession, slug: str) -> Workspace | None:
    """Resolve the workspace a request targets, honouring ``allow_open_workspaces``.

    With open workspaces enabled (default), an unknown slug is *created* on first
    touch and left keyless — that implicit create is what lets the quick-start
    work with no provisioning step.

    With them disabled, an unknown slug resolves to ``None``. That closes two
    holes on a public deployment: an anonymous caller can no longer grow the
    ``workspaces`` table by requesting arbitrary slugs, nor pre-create a slug it
    then claims via ``POST /workspaces/{slug}/secure`` before the real team does.
    """
    if not is_valid_slug(slug):
        # Never create (or even look up) a slug that could not have been
        # provisioned: over-long values would otherwise hit the column limit.
        return None
    if settings.allow_open_workspaces:
        return await get_or_create_workspace(db, slug)
    return await get_workspace_by_slug(db, slug)


async def resolve_principal(
    slug: str,
    db: AsyncSession,
    header_key: str | None,
    query_key: str | None,
    bearer: HTTPAuthorizationCredentials | None,
    *,
    ip: str | None = None,
) -> Principal:
    """Resolve a request to a Principal, handling open workspaces.

    Unlike :func:`resolve_credentials`, this never fails for an open workspace
    (no key configured): it returns an open Principal with full access — unless
    ``allow_open_workspaces`` is off, in which case nothing is ever open.

    A client (``ip``) that presents too many rejected credentials is locked out
    with 429 for the rest of the rate-limit window, before its next attempt is
    even evaluated.
    """
    key = header_key or query_key
    bearer_token = bearer.credentials if bearer else None
    if ip and (key or bearer_token):
        ratelimit.reject_if_locked_out(ip)
    workspace = await _resolve_workspace(db, slug)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"workspace '{slug}' not found")

    if not workspace.secured:
        # Open workspace (no shared key). An actor credential may still carry
        # finer-grained permissions, but nothing is enforced here.
        principal = await resolve_credentials(db, workspace, key=key, bearer=bearer_token)
        if principal is not None:
            return principal
        if not settings.allow_open_workspaces:
            # Closed mode: a keyless workspace (one created before the flag was
            # set) is locked rather than world-writable. To recover access, claim
            # its key via POST /{slug}/secure while the flag is still on.
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"workspace '{slug}' has no key and open workspaces are disabled",
            )
        return Principal(
            kind=PrincipalKind.open,
            workspace=workspace,
            role=None,
            permissions=frozenset({Permission.owner}),
        )

    principal = await resolve_credentials(db, workspace, key=key, bearer=bearer_token)
    if principal is None:
        if not (key or bearer_token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"missing credentials (provide the {settings.api_key_header} header or a Bearer token)",
            )
        await _note_rejected_credential(db, workspace, ip)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="invalid credentials")
    return principal


async def _note_rejected_credential(db: AsyncSession, workspace: Workspace, ip: str | None) -> None:
    from app.services import audit

    await audit.record(db, "auth.rejected", workspace=workspace, outcome="denied", ip=ip)
    if ip:
        await ratelimit.record_auth_failure(db, ip)


async def resolve_ws_principal(
    slug: str,
    db: AsyncSession,
    *,
    key: str | None,
    token: str | None,
    ip: str | None = None,
) -> Principal | None:
    """Resolve a WebSocket connection (query/header credentials) to a Principal.

    Returns an open Principal for keyless workspaces, ``None`` when credentials
    are required but missing/invalid — the caller closes the socket with 1008.
    An unknown slug is also ``None`` when open workspaces are disabled, and so
    is a client locked out for too many rejected credentials.
    """
    if ip and (key or token):
        try:
            ratelimit.reject_if_locked_out(ip)
        except HTTPException:
            return None
    workspace = await _resolve_workspace(db, slug)
    if workspace is None:
        return None
    principal = await resolve_credentials(db, workspace, key=key, bearer=token)
    if principal is not None:
        return principal
    if key or token:
        await _note_rejected_credential(db, workspace, ip)
        return None
    if settings.allow_open_workspaces and not workspace.secured and not (key or token):
        return Principal(
            kind=PrincipalKind.open,
            workspace=workspace,
            role=None,
            permissions=frozenset({Permission.owner}),
        )
    return None


def require_action(action: Permission) -> Callable[..., Coroutine[Any, Any, Principal]]:
    """FastAPI dependency factory: resolve the principal and require ``action``."""

    async def dependency(
        slug: str,
        request: Request,
        db: AsyncSession = Depends(get_db),
        header_key: str | None = Security(_header_scheme),
        query_key: str | None = Security(_query_scheme),
        bearer: HTTPAuthorizationCredentials | None = Security(_bearer_scheme),
    ) -> Principal:
        ip = ratelimit.client_ip(request)
        principal = await resolve_principal(slug, db, header_key, query_key, bearer, ip=ip)
        caller = ratelimit.credential_fingerprint(header_key or query_key, bearer.credentials if bearer else None)
        ratelimit.enforce_api_limit(slug, caller or ip)
        if not principal.has(action):
            who = principal.actor_name or (
                "legacy workspace key" if principal.kind == PrincipalKind.legacy_key else "anonymous"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"'{who}' lacks permission '{action.value}'",
            )
        return principal

    return dependency


# Back-compat alias: previously the only gate, equivalent to requiring read.
require_workspace_access = require_action(Permission.read)
