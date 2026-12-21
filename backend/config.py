"""Application configuration. Every value can be overridden with an environment variable."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_float(name, default):
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return float(default)


def _env_int(name, default):
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return int(default)


def _env_bool(name, default):
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    # ---- paths -------------------------------------------------------------
    BASE_DIR = BASE_DIR
    CORE_DIR = BASE_DIR / "core"
    FRONTEND_DIR = BASE_DIR / "frontend"
    DATA_DIR = Path(os.getenv("CRAT_DATA_DIR", BASE_DIR / "data"))

    # ---- voice model (same files and settings as gui_app.py) -----------------
    VOICE_MODEL_PATH = CORE_DIR / "dementia_rf_model.pkl"
    VOICE_SCALER_PATH = CORE_DIR / "scaler.pkl"
    VOICE_INDIAN_ACCENT = True
    VOICE_CONFIDENCE_THRESHOLD = 0.60
    VOICE_MIN_SECONDS = _env_float("CRAT_VOICE_MIN_SECONDS", 10)
    VOICE_MAX_SECONDS = _env_float("CRAT_VOICE_MAX_SECONDS", 120)
    # voice_dimentia appends feature vectors (no audio, no names) to retrain_data.csv
    # in DATA_DIR, exactly like the desktop app. Set to 0 to switch that off.
    LOG_RETRAIN_DATA = _env_bool("CRAT_LOG_RETRAIN_DATA", True)

    # ---- speech content (speech-to-text + language features) -------------------
    # Needs `faster-whisper`. The first run downloads the model (internet needed once).
    # Malayalam recognition is much weaker on small models: try "medium" or "large-v3",
    # or a fine-tuned CTranslate2 model folder, and check the transcripts on real recordings.
    ASR_ENABLED = _env_bool("CRAT_ASR_ENABLED", True)
    ASR_MODEL = os.getenv("CRAT_ASR_MODEL", "small")
    ASR_DEVICE = os.getenv("CRAT_ASR_DEVICE", "cpu")
    ASR_COMPUTE_TYPE = os.getenv("CRAT_ASR_COMPUTE", "int8")
    ASR_MODEL_DIR = os.getenv("CRAT_ASR_MODEL_DIR", str(BASE_DIR / "models" / "asr"))
    SPEECH_MIN_SECONDS = _env_float("CRAT_SPEECH_MIN_SECONDS", 8)
    SPEECH_MAX_SECONDS = _env_float("CRAT_SPEECH_MAX_SECONDS", 150)
    RETURN_TRANSCRIPT = _env_bool("CRAT_RETURN_TRANSCRIPT", True)      # show "what we heard" on the results page
    # Optional trained model for the language features: a joblib file {task_id: {"model", "features"}}.
    LANGUAGE_MODEL_PATH = os.getenv("CRAT_LANGUAGE_MODEL", str(BASE_DIR / "core" / "models" / "language_model.pkl"))
    # Append the language feature numbers (no transcript, no name) to speech_features.csv for research.
    LOG_SPEECH_FEATURES = _env_bool("CRAT_LOG_SPEECH_FEATURES", False)

    # ---- eye tests -----------------------------------------------------------
    BLINK_TOTAL_SECONDS = 60.0          # 5 s calibration + 55 s measurement (gui_app.py)
    # Blinks can also be measured quietly while the person does the voice task (context "voice"),
    # so blinking is not a task of its own and awareness of it does not change the blink rate.
    # Frames in the first BLINK_WARMUP_S seconds are not given to the blink analyser (the analyser then
    # spends its own 5 s on calibration). It needs a 44 s window afterwards, so the warm-up cannot be
    # long inside a 55 s task. The safety cap stops a run that nobody ended.
    BLINK_WARMUP_S = _env_float("CRAT_BLINK_WARMUP_S", 5)
    BLINK_PASSIVE_MAX_SECONDS = _env_float("CRAT_BLINK_PASSIVE_MAX_SECONDS", 80)
    # "improved": rolling baseline, open/close hysteresis, tracking gaps left out (backend/services/signal_proc.py).
    # "crat": the original DementiaAnalyzer unchanged. Gaze has the same switch for its signal handling.
    EYE_ALGORITHM = os.getenv("CRAT_EYE_ALGORITHM", "improved").strip().lower()
    GAZE_TOTAL_TRIALS = 10
    # Leave a camera test out of the overall score when its picture quality is poor
    # (glare on glasses, dark picture, face often missing). Set CRAT_QUALITY_GATE=0 to switch off.
    QUALITY_GATE = _env_bool("CRAT_QUALITY_GATE", True)

    # ---- request limits ------------------------------------------------------
    MAX_FRAME_BYTES = _env_int("CRAT_MAX_FRAME_BYTES", 2 * 1024 * 1024)
    MAX_AUDIO_BYTES = _env_int("CRAT_MAX_AUDIO_BYTES", 40 * 1024 * 1024)
    MAX_CONTENT_LENGTH = MAX_AUDIO_BYTES + 1024 * 1024

    # ---- sessions ------------------------------------------------------------
    SESSION_TTL_SECONDS = _env_int("CRAT_SESSION_TTL", 30 * 60)
    MAX_SESSIONS = _env_int("CRAT_MAX_SESSIONS", 50)

    # ---- server --------------------------------------------------------------
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = _env_int("PORT", 5000)
    DEBUG = _env_bool("FLASK_DEBUG", False)
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*")
    JSON_SORT_KEYS = False
    TESTING = False


class TestConfig(Config):
    TESTING = True
    SESSION_TTL_SECONDS = 60
    LOG_RETRAIN_DATA = False
    LOG_SPEECH_FEATURES = False
