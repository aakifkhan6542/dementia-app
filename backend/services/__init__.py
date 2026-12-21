"""Service container: builds the shared services once and carries the factories that
create the per-session face trackers (replaceable in tests)."""
import os
import time

from backend.services.asr_service import AsrService
from backend.services.face_mesh import FaceMeshService
from backend.services.session_store import SessionStore
from backend.services.speech_service import SpeechService
from backend.services.voice_service import VoiceService


def default_blink_detector_factory():
    from mediapipe_detector import MediaPipeEyeDetector
    from backend.services.face_mesh import require_solutions_api
    require_solutions_api()
    if os.getenv("CRAT_EYE_ALGORITHM", "improved").strip().lower() == "crat":
        return MediaPipeEyeDetector()
    from backend.services.precise_detector import PreciseEyeDetector
    return PreciseEyeDetector()


class Services:
    def __init__(self, config, blink_detector_factory=None, face_mesh_factory=None, voice_analyser_factory=None,
                 clock=None, rng=None, asr_engine_factory=None):
        self.config = config
        self.clock = clock or time.time      # tests pass a fake clock to run a 60 s test instantly
        self.rng = rng
        self.sessions = SessionStore(ttl_seconds=config.SESSION_TTL_SECONDS, max_sessions=config.MAX_SESSIONS)
        self.voice = VoiceService(config, analyser_factory=voice_analyser_factory)
        self.asr = AsrService(config, engine_factory=asr_engine_factory)
        self.speech = SpeechService(config, self.asr)
        self.voice.speech = self.speech            # the voice recording is also transcribed
        self.blink_detector_factory = blink_detector_factory or default_blink_detector_factory
        self.face_mesh_factory = face_mesh_factory or FaceMeshService

    def shutdown(self):
        self.sessions.close_all()
        self.voice.shutdown()
        self.speech.shutdown()
