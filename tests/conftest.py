import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "core"))
os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

import pytest  # noqa: E402

from tests.fakes import (FakeBlinkDetector, FakeClock, FakeFaceMesh,  # noqa: E402
                         install_librosa_stub_if_missing)

LIBROSA_IS_STUB = install_librosa_stub_if_missing()


class Scene:
    """Mutable scripted 'person in front of the camera' shared by the fake trackers."""

    def __init__(self):
        self.face = True
        self.ear = 0.32
        self.ratio = 0.5

    def blink_scene(self):
        return self.face, self.ear

    def gaze_scene(self):
        return self.ratio if self.face else None


@pytest.fixture
def scene():
    return Scene()


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def asr_engine():
    from tests.fakes import FakeAsrEngine
    return FakeAsrEngine()


@pytest.fixture
def app(scene, clock, tmp_path, asr_engine):
    from backend import create_app
    from backend.config import TestConfig

    class Cfg(TestConfig):
        DATA_DIR = tmp_path

    import random
    app = create_app(
        Cfg,
        blink_detector_factory=lambda: FakeBlinkDetector(scene.blink_scene),
        face_mesh_factory=lambda: FakeFaceMesh(scene.gaze_scene),
        clock=clock, rng=random.Random(7), asr_engine_factory=lambda: asr_engine)
    yield app
    app.extensions["crat"].shutdown()


@pytest.fixture
def client(app):
    return app.test_client()
