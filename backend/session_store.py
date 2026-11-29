"""Isolated per-visitor session overlay store for safe public demonstrations.

All interactive mutations (ICP weights, outreach draft approvals/edits, launch checklist
toggles, session-submitted feedback, RICE overrides, release approvals) are isolated by
an anonymous, server-issued session identifier. This is anonymous demo-state isolation,
NOT user authentication or authorization.

Stage 6 hardening:
- Identifiers are issued only by the server (256-bit `secrets.token_urlsafe`). Client-chosen
  or unknown identifiers are never adopted (prevents session fixation); a fresh one is issued.
- Idle TTL (2 h) plus an absolute lifetime (8 h); expired sessions are purged on access.
- Bounded session count with least-recently-used eviction, plus a global cap on the rate
  of new-session creation so a single client cannot churn active visitors out of memory.
- Reset rotates to a brand-new identifier and discards the old state.
"""

from __future__ import annotations

import re
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from backend.engines.icp_scorer import ICPWeights

MAX_SESSIONS = 300
IDLE_TTL_SECONDS = 7200  # 2 hours idle
ABSOLUTE_TTL_SECONDS = 8 * 3600  # 8 hours maximum lifetime
NEW_SESSIONS_PER_MINUTE = 60  # global creation budget (sliding 60 s window)
SESSION_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{43}$")  # token_urlsafe(32)

# Per-session collection bounds (memory protection on a 512 MB instance)
MAX_OUTREACH_DECISIONS = 60
MAX_ASSET_OVERRIDES = 400
MAX_CUSTOM_FEEDBACK = 25
MAX_RICE_OVERRIDES = 40
MAX_RELEASE_APPROVALS = 20


class SessionCapacityError(RuntimeError):
    """Raised when new-session creation is rate limited."""


def is_well_formed_session_id(value: str | None) -> bool:
    return bool(value) and bool(SESSION_ID_PATTERN.match(value or ""))


@dataclass
class SessionState:
    session_id: str
    created_at: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    icp_weights: ICPWeights = field(default_factory=ICPWeights)
    outreach_decisions: dict[str, dict[str, Any]] = field(default_factory=dict)
    asset_status_overrides: dict[str, str] = field(default_factory=dict)
    custom_feedback: list[dict[str, Any]] = field(default_factory=list)
    rice_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    release_approvals: dict[str, dict[str, Any]] = field(default_factory=dict)
    mutation_times: deque = field(default_factory=lambda: deque(maxlen=256))


class SessionStore:
    def __init__(
        self,
        max_sessions: int = MAX_SESSIONS,
        ttl_seconds: int = IDLE_TTL_SECONDS,
        absolute_ttl_seconds: int = ABSOLUTE_TTL_SECONDS,
        new_sessions_per_minute: int = NEW_SESSIONS_PER_MINUTE,
    ):
        self._lock = threading.Lock()
        self._sessions: dict[str, SessionState] = {}
        self._creations: deque[float] = deque()
        self.max_sessions = max_sessions
        self.ttl_seconds = ttl_seconds
        self.absolute_ttl_seconds = absolute_ttl_seconds
        self.new_sessions_per_minute = new_sessions_per_minute

    def __len__(self) -> int:
        return len(self._sessions)

    def _expired(self, s: SessionState, now: float) -> bool:
        return (now - s.last_seen) > self.ttl_seconds or (now - s.created_at) > self.absolute_ttl_seconds

    def _evict_stale(self, now: float) -> None:
        for sid in [sid for sid, s in self._sessions.items() if self._expired(s, now)]:
            del self._sessions[sid]
        if len(self._sessions) >= self.max_sessions:
            oldest = sorted(self._sessions.values(), key=lambda s: s.last_seen)
            for s in oldest[: len(self._sessions) - self.max_sessions + 1]:
                self._sessions.pop(s.session_id, None)

    def _create(self, now: float) -> SessionState:
        while self._creations and now - self._creations[0] > 60.0:
            self._creations.popleft()
        if len(self._creations) >= self.new_sessions_per_minute:
            raise SessionCapacityError("New demo sessions are temporarily rate limited. Please retry shortly.")
        self._creations.append(now)
        self._evict_stale(now)
        sid = secrets.token_urlsafe(32)
        st = SessionState(session_id=sid, created_at=now, last_seen=now)
        self._sessions[sid] = st
        return st

    def get_or_create(self, session_id: str | None) -> tuple[SessionState, bool]:
        """Return the existing server-issued session, or issue a NEW server-generated one.

        Unknown, expired, or malformed identifiers are never adopted.
        """
        now = time.time()
        with self._lock:
            if is_well_formed_session_id(session_id):
                st = self._sessions.get(session_id)  # type: ignore[arg-type]
                if st is not None and not self._expired(st, now):
                    st.last_seen = now
                    return st, False
                if st is not None:
                    del self._sessions[st.session_id]
            return self._create(now), True

    def peek(self, session_id: str | None) -> SessionState | None:
        """Return an existing, unexpired server-issued session without creating one."""
        if not is_well_formed_session_id(session_id):
            return None
        now = time.time()
        with self._lock:
            st = self._sessions.get(session_id)  # type: ignore[arg-type]
            if st is None or self._expired(st, now):
                return None
            st.last_seen = now
            return st

    def reset(self, session_id: str) -> SessionState:
        """Discard the old state and rotate to a brand-new server-issued identifier."""
        now = time.time()
        with self._lock:
            self._sessions.pop(session_id, None)
            return self._create(now)

    def record_mutation(self, state: SessionState, limit_per_minute: int) -> bool:
        """Sliding-window per-session mutation rate limit. Returns False when exceeded."""
        now = time.time()
        with self._lock:
            times = state.mutation_times
            while times and now - times[0] > 60.0:
                times.popleft()
            if len(times) >= limit_per_minute:
                return False
            times.append(now)
            return True
