"""Isolated per-visitor session overlay store for safe public demonstrations.

All interactive mutations (ICP weights, outreach draft approvals/edits, launch checklist
toggles, session-submitted feedback, RICE overrides, release approvals) are isolated by
anonymous session UUID with bounded memory and idle TTL.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from backend.engines.icp_scorer import ICPWeights

MAX_SESSIONS = 500
IDLE_TTL_SECONDS = 7200  # 2 hours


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


class SessionStore:
    def __init__(self, max_sessions: int = MAX_SESSIONS, ttl_seconds: int = IDLE_TTL_SECONDS):
        self._lock = threading.Lock()
        self._sessions: dict[str, SessionState] = {}
        self.max_sessions = max_sessions
        self.ttl_seconds = ttl_seconds

    def _evict_stale(self, now: float) -> None:
        expired = [sid for sid, s in self._sessions.items() if (now - s.last_seen) > self.ttl_seconds]
        for sid in expired:
            del self._sessions[sid]
        if len(self._sessions) >= self.max_sessions:
            oldest = sorted(self._sessions.values(), key=lambda s: s.last_seen)
            for s in oldest[: max(1, len(self._sessions) - self.max_sessions + 1)]:
                self._sessions.pop(s.session_id, None)

    def get_or_create(self, session_id: str | None) -> tuple[SessionState, bool]:
        now = time.time()
        with self._lock:
            self._evict_stale(now)
            if session_id and session_id in self._sessions:
                st = self._sessions[session_id]
                st.last_seen = now
                return st, False
            new_id = session_id if (session_id and len(session_id) <= 64 and session_id.replace("-", "").isalnum()) else str(uuid.uuid4())
            st = SessionState(session_id=new_id, created_at=now, last_seen=now)
            self._sessions[new_id] = st
            return st, True

    def reset(self, session_id: str) -> SessionState:
        now = time.time()
        with self._lock:
            st = SessionState(session_id=session_id, created_at=now, last_seen=now)
            self._sessions[session_id] = st
            return st
