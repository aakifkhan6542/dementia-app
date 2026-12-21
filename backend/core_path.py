"""Puts ./core on sys.path.

The modules in ./core (scoring, dementia_analyzer, crat_events, mediapipe_detector,
voice_dimentia, crat_figures) are the original CRAT files and import each other with
plain absolute imports (``from scoring import risk_level``). Keeping them on sys.path
means they can stay byte-for-byte identical to the repository versions.
"""
import sys
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parent.parent / "core"

if str(CORE_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_DIR))
