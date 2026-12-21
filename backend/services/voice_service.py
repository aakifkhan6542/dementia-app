"""Voice test: runs the original CRAT voice pipeline on a recording from the browser.

The analysis itself is core/voice_dimentia.DementiaAnalyser.run_analysis_for_gui (feature
extraction, Indian-accent calibration, scaler, Random Forest, indicators, attribution).
The browser records the 55 s picture description and uploads it as a WAV file; the file
is decoded and resampled to 22.05 kHz by librosa.load inside that method, exactly like a
file passed to the desktop app.

Analysis takes tens of seconds, so it runs in a background worker. The client polls the
session's voice status.
"""
import os
import tempfile
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from backend.errors import bad_request, conflict, unavailable
from backend.services import audio_quality
from backend.services.audio_utils import inspect_wav
from backend.services.utils import to_jsonable


class VoiceService:
    def __init__(self, config, analyser_factory=None):
        self.config = config
        self._factory = analyser_factory
        self._analyser = None
        self._load_lock = threading.Lock()
        self._run_lock = threading.Lock()          # one analysis at a time (CPU heavy)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="voice")
        self.tmp_dir = os.path.join(str(config.DATA_DIR), "tmp")
        self.speech = None        # SpeechService, set by Services: transcribes the same recording

    # ------------------------------------------------------------------ analyser
    def _make_analyser(self):
        try:
            import voice_dimentia
        except Exception as exc:
            raise unavailable(f"The voice analysis module could not be loaded: {exc}", "voice_module_unavailable")

        if not self.config.LOG_RETRAIN_DATA:
            voice_dimentia.log_session_for_retraining = lambda *a, **k: None

        class WebDementiaAnalyser(voice_dimentia.DementiaAnalyser):
            def save_to_excel(self, *args, **kwargs):   # no per-patient spreadsheet on the server
                return None

        os.makedirs(str(self.config.DATA_DIR), exist_ok=True)
        try:
            return WebDementiaAnalyser(
                model_path=str(self.config.VOICE_MODEL_PATH),
                scaler_path=str(self.config.VOICE_SCALER_PATH),
                indian_accent=self.config.VOICE_INDIAN_ACCENT,
                confidence_threshold=self.config.VOICE_CONFIDENCE_THRESHOLD,
                output_dir=str(self.config.DATA_DIR))
        except Exception as exc:
            raise unavailable(f"The voice model could not be loaded: {exc}", "voice_model_unavailable")

    @property
    def analyser(self):
        if self._analyser is None:
            with self._load_lock:
                if self._analyser is None:
                    self._analyser = (self._factory or self._make_analyser)()
        return self._analyser

    def warm_up(self):
        """Load the model ahead of the first request. Returns True on success."""
        try:
            self.analyser
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------ jobs
    def submit(self, session, wav_bytes, language=None):
        """Validate the upload and start the analysis. Returns immediately."""
        rate, channels, duration = inspect_wav(wav_bytes)
        if duration < self.config.VOICE_MIN_SECONDS:
            raise bad_request(
                f"The recording is {duration:.0f} s long; at least {self.config.VOICE_MIN_SECONDS:.0f} s is needed.",
                "audio_too_short")
        if duration > self.config.VOICE_MAX_SECONDS:
            raise bad_request(
                f"The recording is {duration:.0f} s long; the limit is {self.config.VOICE_MAX_SECONDS:.0f} s.",
                "audio_too_long")
        with session.lock:
            if session.voice and session.voice.get("status") == "processing":
                raise conflict("A voice analysis is already running for this session.", "voice_busy")
            session.voice = {"status": "processing", "progress": {"step": "Queued", "pct": 0},
                             "duration_s": round(duration, 1), "sample_rate": rate, "result": None, "error": None,
                             "submitted_at": time.time(),
                             "audio_quality": audio_quality.assess(wav_bytes)}
        # Fail fast, in the request, if the model/module cannot load. The session must not be left
        # "processing", or every retry would be refused as busy.
        try:
            self.analyser
        except Exception:
            with session.lock:
                session.voice = None
            raise
        job = None
        language = language or session.patient.get("language", "en")
        if self.speech is not None:
            job = self.speech.prepare_voice(session, language)
        self._executor.submit(self._run, session, wav_bytes, job, language)

    def _run(self, session, wav_bytes, job=None, language="en"):
        path = None
        voice_ok = False
        try:
            os.makedirs(self.tmp_dir, exist_ok=True)
            fd, path = tempfile.mkstemp(suffix=".wav", dir=self.tmp_dir)
            with os.fdopen(fd, "wb") as fh:
                fh.write(wav_bytes)

            def progress(step, pct):
                with session.lock:
                    if session.voice:
                        session.voice["progress"] = {"step": step, "pct": pct}

            with self._run_lock:
                result = self.analyser.run_analysis_for_gui(
                    audio_file=path, plot=False, ensemble=True, progress_callback=progress)
            with session.lock:
                if session.voice is None:           # session deleted meanwhile
                    return
                if result.get("error"):
                    session.voice.update(status="error", error=str(result["error"]))
                else:
                    session.voice.update(status="done", result=to_jsonable(result),
                                         progress={"step": "Done", "pct": 100})
                    voice_ok = True
            # the voice result is already stored; now transcribe the same recording
            if job and self.speech is not None:
                if voice_ok:
                    self.speech.run_file(session, "picture_a", path, language, job)
                else:
                    self.speech.voice_failed(session, job)
        except Exception as exc:
            traceback.print_exc()
            with session.lock:
                if session.voice is not None:
                    session.voice.update(status="error", error=str(exc))
            if job and self.speech is not None:
                self.speech.voice_failed(session, job)
        finally:
            if path:
                try:
                    os.remove(path)
                except OSError:
                    pass

    def shutdown(self):
        self._executor.shutdown(wait=False, cancel_futures=True)
