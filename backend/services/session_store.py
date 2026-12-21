"""In-memory session store. One session = one person doing one screening run.

Nothing is written to disk here, matching the desktop app's design (no cross-session
logs for blink and gaze). Sessions expire after SESSION_TTL_SECONDS of inactivity.
"""
import threading
import time
import uuid


class Session:
    def __init__(self, patient=None):
        self.id = uuid.uuid4().hex
        self.created = time.time()
        self.last_seen = self.created
        self.patient = patient or {}
        self.blink = None          # BlinkRun
        self.gaze = None           # GazeRun
        self.voice = None          # dict managed by VoiceService
        self.preflight = None      # face tracker used only by the set-up picture check
        self.speech = {}           # task id -> status dict managed by SpeechService
        self.lock = threading.RLock()

    def touch(self):
        self.last_seen = time.time()

    def close(self):
        for run in (self.blink, self.gaze):
            if run is not None:
                try:
                    run.close()
                except Exception:
                    pass
        if self.preflight is not None:
            try:
                self.preflight.close()
            except Exception:
                pass
        self.preflight = None
        self.speech = None
        self.blink = None
        self.gaze = None
        self.voice = None


class SessionStore:
    def __init__(self, ttl_seconds=1800, max_sessions=50, clock=time.time):
        self.ttl = ttl_seconds
        self.max_sessions = max_sessions
        self.clock = clock
        self._sessions = {}
        self._lock = threading.Lock()

    def create(self, patient=None):
        with self._lock:
            self._purge_locked()
            if len(self._sessions) >= self.max_sessions:
                return None
            session = Session(patient)
            self._sessions[session.id] = session
            return session

    def get(self, session_id):
        with self._lock:
            self._purge_locked()
            session = self._sessions.get(session_id)
            if session is not None:
                session.touch()
            return session

    def delete(self, session_id):
        with self._lock:
            session = self._sessions.pop(session_id, None)
        if session is None:
            return False
        session.close()
        return True

    def count(self):
        with self._lock:
            self._purge_locked()
            return len(self._sessions)

    def _purge_locked(self):
        now = time.time()
        expired = [sid for sid, s in self._sessions.items() if now - s.last_seen > self.ttl]
        for sid in expired:
            self._sessions.pop(sid).close()

    def close_all(self):
        with self._lock:
            sessions = list(self._sessions.values())
            self._sessions.clear()
        for s in sessions:
            s.close()
