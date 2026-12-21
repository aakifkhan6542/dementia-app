"""Test doubles. Nothing in here is used by the running application.

The sandbox these tests were written in has no webcam, no MediaPipe face-mesh model and
no librosa, so the tests replace exactly those three things:

  * FakeBlinkDetector / FakeFaceMesh  -> return scripted eye landmarks instead of running MediaPipe
  * librosa stub                      -> a small numpy implementation, installed ONLY if real
                                         librosa is missing. It exercises the plumbing (upload,
                                         decode, model, scoring); the numbers it produces are not
                                         identical to real librosa.
Everything else (analyzer, gaze state machine, scoring, Flask app) is the real code.
"""
import io
import sys
import time
import types
import wave

import cv2
import numpy as np


class FakeClock:
    def __init__(self, start=None):
        self.t = time.time() if start is None else start

    def __call__(self):
        return self.t

    def advance(self, dt):
        self.t += dt
        return self.t


def make_jpeg(width=640, height=480, seed=0):
    rng = np.random.default_rng(seed)
    img = (rng.random((height, width, 3)) * 255).astype(np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


class FakeBlinkDetector:
    """Same interface as core/mediapipe_detector.MediaPipeEyeDetector.process_frame."""

    def __init__(self, scene):
        self.scene = scene            # callable() -> (face_detected, ear)
        self.closed = False

    def process_frame(self, frame):
        face, ear = self.scene()
        if not face:
            return {"face_detected": False}
        return {"face_detected": True, "left_ear": ear, "right_ear": ear, "face_landmarks": None}

    def close(self):
        self.closed = True


# landmark layout used by FakeFaceMesh (pixel coordinates in the mirrored frame)
RIGHT_EYE = (200, 260)     # landmarks 33 / 133   (eye holding iris 469-472)
LEFT_EYE = (340, 400)      # landmarks 362 / 263  (eye holding iris 474-477)


class FakeFaceMesh:
    """Same interface as backend.services.face_mesh.FaceMeshService."""

    def __init__(self, scene):
        self.scene = scene            # callable() -> None (no face) or iris ratio 0..1
        self.closed = False
        self.frame_widths = []

    def mesh_points(self, frame_bgr):
        self.frame_widths.append(frame_bgr.shape[1])
        ratio = self.scene()
        if ratio is None:
            return None
        pts = np.zeros((478, 2), dtype=int)
        pts[33] = (RIGHT_EYE[0], 300)
        pts[133] = (RIGHT_EYE[1], 300)
        pts[362] = (LEFT_EYE[0], 300)
        pts[263] = (LEFT_EYE[1], 300)
        # upper / lower lid points so the picture-quality check can box the eyes (not used by the gaze maths)
        for idx, dx, dy in ((159, .5, -10), (145, .5, 10), (160, .25, -8), (144, .25, 8), (158, .75, -8), (153, .75, 8)):
            pts[idx] = (int(RIGHT_EYE[0] + dx * (RIGHT_EYE[1] - RIGHT_EYE[0])), 300 + dy)
        for idx, dx, dy in ((386, .5, -10), (374, .5, 10), (385, .25, -8), (380, .25, 8), (387, .75, -8), (373, .75, 8)):
            pts[idx] = (int(LEFT_EYE[0] + dx * (LEFT_EYE[1] - LEFT_EYE[0])), 300 + dy)
        rc = RIGHT_EYE[0] + ratio * (RIGHT_EYE[1] - RIGHT_EYE[0])
        lc = LEFT_EYE[0] + ratio * (LEFT_EYE[1] - LEFT_EYE[0])
        for i in (469, 470, 471, 472):
            pts[i] = (int(round(rc)), 300)
        for i in (474, 475, 476, 477):
            pts[i] = (int(round(lc)), 300)
        return pts

    def close(self):
        self.closed = True


# ----------------------------------------------------------------------------- audio
def make_wav(seconds=20.0, sr=44100, seed=1):
    """A synthetic voiced signal with pauses, as 16-bit mono WAV bytes."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * sr)) / sr
    f0 = 120 + 15 * np.sin(2 * np.pi * 0.3 * t)
    phase = 2 * np.pi * np.cumsum(f0) / sr
    sig = sum(np.sin(k * phase) / k for k in range(1, 8))
    env = (np.sin(2 * np.pi * 0.6 * t) > -0.3).astype(float)          # speech bursts with pauses
    env = np.convolve(env, np.ones(2000) / 2000, mode="same")
    sig = sig * env * 0.3 + rng.normal(0, 0.003, len(t))
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def install_librosa_stub_if_missing():
    """Register a minimal librosa substitute. Returns True if the stub was installed."""
    try:
        import librosa  # noqa: F401
        return False
    except ImportError:
        pass
    from scipy import fft as sfft
    from scipy.io import wavfile
    from scipy.signal import resample_poly

    def _mel_fb(sr, n_fft, n_mels=128):
        def hz2mel(f): return 2595 * np.log10(1 + f / 700)
        def mel2hz(m): return 700 * (10 ** (m / 2595) - 1)
        mels = np.linspace(hz2mel(0), hz2mel(sr / 2), n_mels + 2)
        hz = mel2hz(mels)
        bins = np.floor((n_fft + 1) * hz / sr).astype(int)
        fb = np.zeros((n_mels, n_fft // 2 + 1))
        for m in range(1, n_mels + 1):
            lo, c, hi = bins[m - 1], bins[m], bins[m + 1]
            for k in range(lo, c):
                fb[m - 1, k] = (k - lo) / max(c - lo, 1)
            for k in range(c, hi):
                fb[m - 1, k] = (hi - k) / max(hi - c, 1)
        return fb

    def _frames(y, n_fft, hop):
        y = np.pad(y, n_fft // 2)
        n = 1 + (len(y) - n_fft) // hop
        idx = np.arange(n)[:, None] * hop + np.arange(n_fft)
        return y[idx]

    def mfcc(y=None, sr=22050, n_fft=2048, hop_length=512, n_mfcc=20, **_):
        fr = _frames(np.asarray(y, dtype=float), n_fft, hop_length) * np.hanning(n_fft)
        power = np.abs(np.fft.rfft(fr, axis=1)) ** 2
        mel = power @ _mel_fb(sr, n_fft).T
        db = 10 * np.log10(np.maximum(mel, 1e-10))
        db = np.maximum(db, db.max() - 80)
        return sfft.dct(db, type=2, axis=1, norm="ortho")[:, :n_mfcc].T

    def rms(y=None, frame_length=2048, hop_length=512, **_):
        fr = _frames(np.asarray(y, dtype=float), frame_length, hop_length)
        return np.sqrt(np.mean(fr ** 2, axis=1))[None, :]

    def spectral_centroid(y=None, sr=22050, hop_length=512, **_):
        fr = _frames(np.asarray(y, dtype=float), 2048, hop_length) * np.hanning(2048)
        mag = np.abs(np.fft.rfft(fr, axis=1))
        freqs = np.fft.rfftfreq(2048, 1 / sr)
        return ((mag * freqs).sum(1) / (mag.sum(1) + 1e-9))[None, :]

    def yin(y, fmin=65, fmax=2093, sr=22050, frame_length=2048, hop_length=512, **_):
        fr = _frames(np.asarray(y, dtype=float), frame_length, hop_length)
        out = np.zeros(len(fr))
        lo, hi = int(sr / fmax), int(sr / fmin)
        for i, f in enumerate(fr):
            f = f - f.mean()
            ac = np.correlate(f[:1024], f[:1024 + hi], "valid")[:hi]
            if ac.size > lo and ac[0] > 1e-9:
                out[i] = sr / (lo + int(np.argmax(ac[lo:hi])))
        return out

    def note_to_hz(note):
        table = {"C2": 65.406, "C7": 2093.005}
        return table[note]

    def load(path, sr=22050, mono=True, **_):
        rate, data = wavfile.read(path)
        data = data.astype(np.float32) / 32768.0
        if data.ndim > 1:
            data = data.mean(axis=1)
        if rate != sr:
            g = np.gcd(rate, sr)
            data = resample_poly(data, sr // g, rate // g).astype(np.float32)
        return data, sr

    def frames_to_time(frames, sr=22050, hop_length=512, **_):
        return np.asarray(frames) * hop_length / float(sr)

    lib = types.ModuleType("librosa")
    lib.__is_test_stub__ = True
    lib.load, lib.yin, lib.note_to_hz, lib.frames_to_time = load, yin, note_to_hz, frames_to_time
    feat = types.ModuleType("librosa.feature")
    feat.mfcc, feat.rms, feat.spectral_centroid = mfcc, rms, spectral_centroid
    lib.feature = feat
    sys.modules["librosa"] = lib
    sys.modules["librosa.feature"] = feat
    return True


class FakeAsrEngine:
    """Stands in for Whisper. `reply` is the transcript dict (or a function of (path, language))
    returned for every recording; `calls` records what it was asked to transcribe."""

    def __init__(self):
        self.reply = {"text": "", "segments": [], "words": [], "duration": 55.0, "confidence": 0.9}
        self.calls = []
        self.fail_with = None

    def loaded(self):
        return True

    def transcribe(self, path, language):
        import os
        self.calls.append({"path": path, "language": language, "file_existed": os.path.exists(path)})
        if self.fail_with:
            raise RuntimeError(self.fail_with)
        return self.reply(path, language) if callable(self.reply) else dict(self.reply)


def transcript(text, duration=55.0, confidence=0.9, gap_after=None):
    """A transcript dict with evenly spaced word timestamps. gap_after: {word index: seconds of silence}."""
    gap_after = gap_after or {}
    words, t = [], 0.5
    for i, w in enumerate(text.split()):
        words.append({"word": w, "start": round(t, 2), "end": round(t + 0.3, 2), "prob": confidence})
        t += 0.3 + 0.1 + gap_after.get(i, 0.0)
    return {"text": text, "segments": [{"start": 0.0, "end": t, "text": text}], "words": words,
            "duration": duration, "confidence": confidence}
