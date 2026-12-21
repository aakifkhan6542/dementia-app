"""Speech-content tasks: record, transcribe, analyse the language.

Tasks (see data/speech_tasks.json):
  picture_a  the picture description of the existing voice test. Its recording is analysed
             by the original voice model (VoiceService) and, in the same worker, transcribed
             here, so one recording feeds both.
  picture_b  a second picture
  fluency    name animals for 60 seconds
  recall     hear a short story, then retell it

The results are separate signals. They are NOT part of the overall score: there is no
validated model for them yet. If a trained model file is supplied (config.LANGUAGE_MODEL_PATH)
its probability is shown next to the signals as `model_score`.
"""
import csv
import os
import tempfile
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from backend.errors import bad_request, conflict, not_found, unavailable
from backend.services.audio_utils import inspect_wav
from backend.services.language_features import FEATURE_ORDER, analyse, load_definitions
from backend.services.utils import to_jsonable

LANGUAGES = ("en", "ml")


class LanguageModels:
    """Optional trained model per task: {task_id: {"model": sklearn model, "features": [names]}}."""

    def __init__(self, path):
        self.path = Path(path) if path else None
        self._data = None
        self._tried = False

    def _load(self):
        if not self._tried:
            self._tried = True
            try:
                if self.path and self.path.is_file():
                    import joblib
                    self._data = joblib.load(self.path)
            except Exception:
                traceback.print_exc()
                self._data = None
        return self._data

    def score(self, task_id, features):
        data = self._load()
        entry = data.get(task_id) if isinstance(data, dict) else None
        if not entry:
            return None
        try:
            names = entry["features"]
            fill = entry.get("impute", {})
            row = [[float(features.get(n) if features.get(n) is not None else fill.get(n, 0.0)) for n in names]]
            return round(float(entry["model"].predict_proba(row)[0][1]) * 100.0, 1)
        except Exception:
            traceback.print_exc()
            return None


class SpeechService:
    def __init__(self, config, asr):
        self.config = config
        self.asr = asr
        self.defs = load_definitions()
        self.models = LanguageModels(getattr(config, "LANGUAGE_MODEL_PATH", None))
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="speech")
        self._asr_lock = threading.Lock()            # one transcription at a time (CPU heavy)
        self._csv_lock = threading.Lock()
        self.tmp_dir = os.path.join(str(config.DATA_DIR), "tmp")

    # ------------------------------------------------------------------ definitions
    def task(self, task_id):
        t = self.defs["tasks"].get(task_id)
        if t is None:
            raise not_found(f"Unknown speech task '{task_id}'.", "unknown_task")
        return t

    def public_tasks(self, lang):
        """What the browser needs: kinds, durations and the story text (not the scoring lists)."""
        out = {}
        for tid, t in self.defs["tasks"].items():
            item = {"kind": t["kind"], "duration_s": t["duration_s"], "min_s": t["min_s"]}
            if t["kind"] == "recall":
                item["story"] = t["story"][lang]
            out[tid] = item
        return out

    # ------------------------------------------------------------------ session state
    def _set(self, session, task_id, job, **fields):
        with session.lock:
            if session.speech is None:                      # session deleted meanwhile
                return False
            entry = session.speech.get(task_id)
            if entry is None or entry.get("job") != job:    # a newer attempt replaced this one
                return False
            entry.update(fields)
            return True

    def status(self, session, task_id=None):
        with session.lock:
            def view(e):
                body = {"status": e["status"], "language": e.get("language")}
                if e["status"] == "done":
                    body["result"] = e["result"]
                if e["status"] in ("error", "unavailable"):
                    body["error"] = e.get("error")
                return body
            if task_id is not None:
                self.task(task_id)
                e = (session.speech or {}).get(task_id)
                return view(e) if e else {"status": "not_started"}
            return {tid: view(e) for tid, e in (session.speech or {}).items()}

    # ------------------------------------------------------------------ analysis (runs in a worker)
    def run_file(self, session, task_id, path, language, job):
        try:
            with self._asr_lock:
                asr = self.asr.transcribe(path, language)
            result = analyse(task_id, self.task(task_id), language, asr, self.defs)
            result["model_score"] = self.models.score(task_id, result["features"])
            self._log(task_id, language, result)
            if not self.config.RETURN_TRANSCRIPT:
                result["transcript"] = None
            self._set(session, task_id, job, status="done", result=to_jsonable(result), error=None)
        except Exception as exc:
            traceback.print_exc()
            self._set(session, task_id, job, status="error", error=f"Speech analysis failed: {exc}")

    def _log(self, task_id, language, result):
        if not self.config.LOG_SPEECH_FEATURES:
            return
        try:
            os.makedirs(str(self.config.DATA_DIR), exist_ok=True)
            path = Path(str(self.config.DATA_DIR)) / "speech_features.csv"
            with self._csv_lock:
                new = not path.exists()
                with open(path, "a", newline="", encoding="utf-8") as fh:
                    w = csv.writer(fh)
                    if new:
                        w.writerow(["utc_time", "task", "language", "reliable"] + FEATURE_ORDER)
                    f = result["features"]
                    w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), task_id, language, result["reliable"]]
                               + ["" if f.get(k) is None else f[k] for k in FEATURE_ORDER])
        except OSError:
            traceback.print_exc()

    # ------------------------------------------------------------------ picture_a (via the voice test)
    def prepare_voice(self, session, language):
        """Called when a voice recording is accepted. Returns the job id to pass to run_file, or None."""
        with session.lock:
            if session.speech is None:
                return None
            if not self.asr.available():
                session.speech["picture_a"] = {"status": "unavailable", "language": language, "job": None,
                                               "error": "Speech-to-text is not installed on this server."}
                return None
            job = uuid.uuid4().hex
            session.speech["picture_a"] = {"status": "processing", "language": language, "job": job,
                                           "result": None, "error": None}
            return job

    def voice_failed(self, session, job):
        if job:
            self._set(session, "picture_a", job, status="error", error="The voice recording could not be analysed.")

    # ------------------------------------------------------------------ the other tasks
    def submit(self, session, task_id, wav_bytes, language):
        task = self.task(task_id)
        if task_id == "picture_a":
            raise bad_request("The first picture is recorded with the voice test (POST .../voice).", "use_voice_endpoint")
        if language not in LANGUAGES:
            raise bad_request("'lang' must be 'en' or 'ml'.", "invalid_field")
        if not self.asr.available():
            raise unavailable("Speech-to-text (faster-whisper) is not installed or is switched off on this server.",
                              "asr_unavailable")
        _, _, duration = inspect_wav(wav_bytes)
        if duration < self.config.SPEECH_MIN_SECONDS:
            raise bad_request(f"The recording is {duration:.0f} s long; at least "
                              f"{self.config.SPEECH_MIN_SECONDS:.0f} s is needed.", "audio_too_short")
        if duration > self.config.SPEECH_MAX_SECONDS:
            raise bad_request(f"The recording is {duration:.0f} s long; the limit is "
                              f"{self.config.SPEECH_MAX_SECONDS:.0f} s.", "audio_too_long")
        job = uuid.uuid4().hex
        with session.lock:
            if session.speech is None:
                raise not_found("Session not found.", "session_not_found")
            cur = session.speech.get(task_id)
            if cur and cur["status"] == "processing":
                raise conflict(f"The '{task_id}' recording is already being analysed.", "speech_busy")
            session.speech[task_id] = {"status": "processing", "language": language, "job": job,
                                       "result": None, "error": None, "duration_s": round(duration, 1)}
        os.makedirs(self.tmp_dir, exist_ok=True)
        fd, path = tempfile.mkstemp(suffix=".wav", dir=self.tmp_dir)
        with os.fdopen(fd, "wb") as fh:
            fh.write(wav_bytes)
        self._executor.submit(self._job, session, task, task_id, path, language, job)

    def _job(self, session, task, task_id, path, language, job):
        try:
            self.run_file(session, task_id, path, language, job)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    def shutdown(self):
        self._executor.shutdown(wait=False, cancel_futures=True)
