import uuid
from datetime import datetime

from app.models.models import ActorRole, HandoffStatus, Permission, TaskStatus
from pydantic import BaseModel, ConfigDict, Field, model_validator

# Column-backed limits: values longer than the database column must fail
# validation (422) instead of reaching Postgres and failing there (500).
MAX_NAME = 128  # String(128) columns: actor/author/assignee names
MAX_TEXT = 16_000  # free-text fields (Text columns, bounded to keep rows sane)
# Workspace slugs: what may be provisioned or implicitly created. Letters,
# digits, ".", "_" and "-", starting with a letter or digit, up to 128 chars
# (the column width). Rules out path tricks, spaces and unbounded lengths.
SLUG_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$"


def _reject_nul(value):
    """Recursively refuse NUL characters: Postgres text can't store them (they
    surfaced as 500s), and no legitimate field contains one."""
    if isinstance(value, str):
        if "\x00" in value:
            raise ValueError("NUL characters are not allowed")
    elif isinstance(value, dict):
        for v in value.values():
            _reject_nul(v)
    elif isinstance(value, list | tuple):
        for v in value:
            _reject_nul(v)
    return value


class InputModel(BaseModel):
    """Base for request bodies: rejects NUL characters anywhere in the payload."""

    @model_validator(mode="before")
    @classmethod
    def _no_nul(cls, data):
        return _reject_nul(data)


class WorkspaceSummary(BaseModel):
    slug: str
    name: str
    task_count: int = 0
    open_task_count: int = 0
    decision_count: int = 0
    open_handoff_count: int = 0
    active_developers: list[str] = Field(default_factory=list)
    active_claim_count: int = 0


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str
    created_at: datetime


class WorkspaceCreated(WorkspaceOut):
    """Returned once at provisioning time; the api_key is shown only here."""

    api_key: str | None


class WorkspaceListItem(WorkspaceOut):
    """A workspace in a directory listing: ``secured`` flags whether it needs a key."""

    secured: bool


class WorkspaceSecured(BaseModel):
    """Returned once when an open workspace is secured; the key is shown only here."""

    slug: str
    secured: bool
    api_key: str | None


class WorkspaceKeyRotated(BaseModel):
    """Returned once when the workspace key rotates; the new key is shown only here."""

    slug: str
    api_key: str | None


class DecisionIn(InputModel):
    title: str = Field(min_length=1, max_length=512)
    reason: str | None = Field(default=None, max_length=MAX_TEXT)
    related_files: str | None = Field(default=None, max_length=MAX_TEXT)
    # Ignored when authenticated with a per-actor key/token: the actor's own
    # name is recorded instead. Honoured for shared credentials (open
    # workspaces, the legacy workspace key), which identify no one in particular.
    made_by: str | None = Field(default=None, max_length=MAX_NAME)
    task_id: uuid.UUID | None = None  # link this decision to a task


class DecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    reason: str | None
    related_files: str | None
    made_by: str | None
    task_id: uuid.UUID | None
    created_at: datetime


class TaskIn(InputModel):
    title: str = Field(min_length=1, max_length=512)
    assigned_to: str | None = Field(default=None, max_length=MAX_NAME)
    # Same attribution rule as DecisionIn.made_by.
    created_by: str | None = Field(default=None, max_length=MAX_NAME)
    status: TaskStatus = TaskStatus.todo


class TaskUpdate(InputModel):
    title: str | None = Field(default=None, min_length=1, max_length=512)
    status: TaskStatus | None = None
    assigned_to: str | None = Field(default=None, max_length=MAX_NAME)


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    status: TaskStatus
    assigned_to: str | None
    created_by: str | None
    created_at: datetime
    updated_at: datetime | None


# ---------------------------------------------------------------------------
# Session handoffs
# ---------------------------------------------------------------------------


class HandoffIn(InputModel):
    """Create a handoff. ``summary`` is required; everything else is optional
    context that helps the next session resume safely."""

    summary: str = Field(min_length=1, max_length=8000)
    task_id: uuid.UUID | None = None
    recipient: str | None = Field(default=None, max_length=128)
    branch: str | None = Field(default=None, max_length=256)
    worktree: str | None = Field(default=None, max_length=512)
    files_changed: str | None = Field(default=None, max_length=8000)
    commands_run: str | None = Field(default=None, max_length=8000)
    blockers: str | None = Field(default=None, max_length=8000)
    next_action: str | None = Field(default=None, max_length=2000)
    created_by: str | None = Field(default=None, max_length=128)


class HandoffOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID | None
    created_by: str | None
    recipient: str | None
    branch: str | None
    worktree: str | None
    summary: str
    files_changed: str | None
    commands_run: str | None
    blockers: str | None
    next_action: str | None
    status: HandoffStatus
    created_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by: str | None
    resolved_at: datetime | None
    resolved_by: str | None


class PresenceIn(InputModel):
    actor_name: str = Field(min_length=1, max_length=MAX_NAME)
    actor_type: str = Field(default="human", min_length=1, max_length=32)
    current_file: str | None = Field(default=None, max_length=512)
    current_task: str | None = Field(default=None, max_length=512)


class PresenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_name: str
    actor_type: str
    current_file: str | None
    current_task: str | None
    last_seen: datetime


# ---------------------------------------------------------------------------
# Actors, access grants, and tokens
# ---------------------------------------------------------------------------


class ActorIn(InputModel):
    name: str = Field(min_length=1, max_length=128)
    role: ActorRole = ActorRole.writer
    permissions: list[Permission] | None = None  # defaults to the role's grants


class ActorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    role: ActorRole
    active: bool
    created_at: datetime


class ActorToken(BaseModel):
    """Minted bearer token for an actor (returned from the login endpoint)."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenRequest(InputModel):
    """Login: exchange an actor (or legacy workspace) API key for a JWT."""

    api_key: str = Field(min_length=1, max_length=512)


class ActorKeyRotated(BaseModel):
    """Returned once when an actor's key rotates; the new key is shown only here."""

    actor_id: uuid.UUID
    name: str
    api_key: str


class ActorCreated(ActorOut):
    """Returned once at minting; the raw API key is shown only here."""

    api_key: str | None


class OAuthInviteIn(InputModel):
    """Optional constraints on an OAuth invitation."""

    # When set, only a provider account whose *verified* email matches may redeem it.
    email: str | None = Field(default=None, max_length=255)


class OAuthInvite(BaseModel):
    """A signed, single-use invitation linking a Google/GitHub login to an actor.

    Shown once; hand the matching ``login_urls`` entry to the invitee.
    """

    actor_id: uuid.UUID
    actor_name: str
    invite: str
    email: str | None
    expires_in: int
    login_urls: dict[str, str]


class SearchResults(BaseModel):
    query: str
    decisions: list[DecisionOut]
    tasks: list[TaskOut]


class AuditEventOut(BaseModel):
    """One entry in a workspace's audit trail."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    action: str
    actor: str | None
    target: str | None
    outcome: str
    client_ip: str | None
    detail: dict | None
    created_at: datetime


# ---------------------------------------------------------------------------
# File claims (advisory leases)
# ---------------------------------------------------------------------------

MAX_CLAIM_PATHS = 50


class ClaimIn(InputModel):
    """Claim paths or globs before editing them. Re-claiming renews."""

    paths: list[str] = Field(min_length=1, max_length=MAX_CLAIM_PATHS)
    # How long the claim lasts unless renewed or released (1 min to 24 h).
    ttl_seconds: int = Field(default=3600, ge=60, le=86_400)
    # Exclusive: nobody else may claim an overlapping path. Shared: others may
    # hold shared claims too (e.g. several agents reading a module).
    exclusive: bool = True
    reason: str | None = Field(default=None, max_length=1000)
    task_id: uuid.UUID | None = None
    # Same attribution rule as DecisionIn.made_by.
    holder: str | None = Field(default=None, max_length=MAX_NAME)


class ClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    path: str
    holder: str
    exclusive: bool
    reason: str | None
    task_id: uuid.UUID | None
    created_at: datetime
    expires_at: datetime


class ClaimConflict(BaseModel):
    """A requested path that overlaps claims held by someone else."""

    path: str
    held_by: list[ClaimOut]


class ClaimResult(BaseModel):
    ok: bool  # every requested path was granted
    granted: list[ClaimOut]
    conflicts: list[ClaimConflict]


class ClaimCheckIn(InputModel):
    paths: list[str] = Field(min_length=1, max_length=MAX_CLAIM_PATHS)
    holder: str | None = Field(default=None, max_length=MAX_NAME)


class ClaimCheck(BaseModel):
    path: str
    # True when a claim by someone else covers this path.
    claimed_by_others: bool
    claims: list[ClaimOut]


class ReleaseIn(InputModel):
    """Release your claims on these exact paths, or all of them when omitted."""

    paths: list[str] | None = Field(default=None, max_length=MAX_CLAIM_PATHS)
    holder: str | None = Field(default=None, max_length=MAX_NAME)


class ReleaseResult(BaseModel):
    released: list[uuid.UUID]
