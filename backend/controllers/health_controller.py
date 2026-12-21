import importlib.util
import sys

from backend.controllers import services

VERSION = "1.0.0"


def _mediapipe_status():
    try:
        import mediapipe as mp
    except Exception as exc:
        return {"installed": False, "solutions_api": False, "detail": str(exc)}
    ok = hasattr(mp, "solutions")
    return {"installed": True, "version": getattr(mp, "__version__", None), "solutions_api": ok,
            "detail": None if ok else "Needs Python 3.12 + mediapipe==0.10.21 (see SETUP.md)"}


def _librosa_installed():
    if "librosa" in sys.modules:            # already imported (or a test double is registered)
        return True
    try:
        return importlib.util.find_spec("librosa") is not None
    except (ValueError, ImportError):
        return False


def health():
    svc = services()
    return {
        "status": "ok",
        "version": VERSION,
        "sessions": svc.sessions.count(),
        "quality_gate": bool(svc.config.QUALITY_GATE),
        "capabilities": {
            "mediapipe": _mediapipe_status(),
            "librosa": {"installed": _librosa_installed()},
            "voice_model_loaded": svc.voice._analyser is not None,
            "asr": svc.asr.status(),
        },
    }
