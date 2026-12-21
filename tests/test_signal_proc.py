"""Tests for the eye-signal handling in backend/services/signal_proc.py and its use in the blink
and gaze runs. The synthetic signals are made up for these tests (a steady eye with known blinks,
plus noise, slow drift or a tracking gap). They show that the new code behaves as designed on those
signals. They do not show how it behaves on real webcam data."""
import io
import contextlib
import random
import sys
import types

import numpy as np
import pytest

from dementia_analyzer import DementiaAnalyzer
from backend.services.blink_service import BlinkRun
from backend.services.gaze_service import GazeRun
from backend.services.signal_proc import FrameClock, ImprovedBlinkAnalyzer, eye_aspect_ratio, mesh_ear
from tests.fakes import FakeBlinkDetector, FakeClock, FakeFaceMesh

FPS = 15


def make_ear(seed, dur=60, base=0.30, sigma=0.0, n_blinks=18, drift=0.0, gap=None):
    rng = np.random.default_rng(seed)
    n = int(dur * FPS)
    t = np.arange(n) / FPS
    ear = np.full(n, base)
    if drift:
        ear = ear * (1 - drift * np.clip((t - 20) / 20, 0, 1))
    for bt in np.linspace(8, dur - 3, n_blinks) + rng.uniform(-0.3, 0.3, n_blinks):
        i = int(bt * FPS)
        for k, f in enumerate((0.55, 0.3, 0.55)):
            ear[i + k] *= f
    ear = ear + rng.normal(0, sigma, n)
    keep = np.ones(n, bool)
    if gap:
        keep[int(gap[0] * FPS):int(gap[1] * FPS)] = False
    return t[keep], ear[keep]


def run_analyzer(cls, t, ear):
    a = cls()
    with contextlib.redirect_stdout(io.StringIO()):
        for ti, e in zip(t, ear):
            a.detect_blink(e, e, timestamp=1000.0 + ti)
    return a


def mean_counts(**kw):
    orig, new = [], []
    for seed in range(8):
        t, e = make_ear(seed, **kw)
        orig.append(run_analyzer(DementiaAnalyzer, t, e).blink_count)
        new.append(run_analyzer(ImprovedBlinkAnalyzer, t, e).blink_count)
    return float(np.mean(orig)), float(np.mean(new))


# ----------------------------------------------------------------------------- blink analyser
def test_clean_signal_gives_the_same_count_as_crat():
    o, n = mean_counts()
    assert o == n == 18


def test_noise_near_the_threshold_is_not_counted_as_many_blinks():
    o, n = mean_counts(sigma=0.02)
    assert o > 25                       # the original chatters around its single threshold
    assert 17 <= n <= 20                # 18 real blinks


def test_slow_narrowing_of_the_eyes_is_not_counted_as_blinks():
    o, n = mean_counts(drift=0.2, sigma=0.01)
    assert o > 30
    assert n == 18


def test_tracking_gap_is_not_a_blink_and_rate_uses_tracked_time():
    t, e = make_ear(1, gap=(30, 40), sigma=0.01)
    a = run_analyzer(ImprovedBlinkAnalyzer, t, e)
    assert a.gap_count == 1 and 9.5 < a.gap_time < 10.5
    assert a.valid_time < a.measurement_window() - 9
    expected = a.blink_count / a.valid_time * 60
    assert a.calculate_blink_rate() == pytest.approx(expected)
    assert a.calculate_blink_rate() > a.blink_count / a.measurement_window() * 60   # not diluted by the gap
    assert a.has_valid_blink_measurement()


def test_eye_found_again_while_closed_after_a_gap_is_not_a_blink():
    a = ImprovedBlinkAnalyzer()
    with contextlib.redirect_stdout(io.StringIO()):
        t = 1000.0
        for _ in range(int(5.5 * FPS)):
            a.detect_blink(0.3, 0.3, t)
            t += 1 / FPS
        before = a.blink_count
        t += 2.0                                    # frames stop, then the face is back with the eye shut
        a.detect_blink(0.05, 0.05, t)
        t += 1 / FPS
        a.detect_blink(0.30, 0.30, t)
    assert a.blink_count == before
    assert a.gap_count == 1 and a.micro_sleeps == []


def test_face_seen_for_too_little_of_the_window_is_insufficient_data():
    t, e = make_ear(2, gap=(20, 42))                # 22 s of 55 s lost
    a = run_analyzer(ImprovedBlinkAnalyzer, t, e)
    assert a.tracked_share() < 0.75
    assert not a.has_valid_blink_measurement()
    assert a.calculate_dementia_risk()["risk_score"] is None


def test_invalid_ear_values_are_ignored_not_counted():
    a = ImprovedBlinkAnalyzer()
    with contextlib.redirect_stdout(io.StringIO()):
        t = 1000.0
        for i in range(int(8 * FPS)):
            a.detect_blink(0.3, 0.3, t)
            t += 1 / FPS
            if i % 20 == 0:
                assert a.detect_blink(0.0, 0.0, t) is False
                assert a.detect_blink(float("nan"), 0.3, t) is False
    assert a.blink_count == 0


def test_baseline_follows_slow_change_but_cannot_drift_below_75_percent():
    t, e = make_ear(3, base=0.30, n_blinks=5, drift=0.5)        # eyes narrow by 50 %
    a = run_analyzer(ImprovedBlinkAnalyzer, t, e)
    assert a.baseline_ear >= 0.30 * 0.75 - 1e-9
    assert a._cal_baseline == pytest.approx(0.30, abs=0.01)


def test_micro_sleep_still_detected_and_counted_once():
    a = ImprovedBlinkAnalyzer()
    with contextlib.redirect_stdout(io.StringIO()):
        t = 1000.0
        for _ in range(int(6 * FPS)):
            a.detect_blink(0.3, 0.3, t); t += 1 / FPS
        for _ in range(int(0.8 * FPS)):
            a.detect_blink(0.06, 0.06, t); t += 1 / FPS
        for _ in range(int(2 * FPS)):
            a.detect_blink(0.3, 0.3, t); t += 1 / FPS
    assert a.blink_count == 1 and len(a.micro_sleeps) == 1
    assert a.micro_sleeps[0]["duration"] >= 0.5


def test_reset_clears_the_extra_state():
    t, e = make_ear(4, gap=(30, 33))
    a = run_analyzer(ImprovedBlinkAnalyzer, t, e)
    assert a.valid_time > 0 and a.gap_count == 1
    a.reset()
    assert a.valid_time == 0 and a.gap_count == 0 and not a.is_calibrated and a._cal_baseline is None


# ----------------------------------------------------------------------------- frame clock
def test_frame_clock_uses_browser_time_and_keeps_order():
    c = FrameClock()
    s1 = c.stamp(10_000, 500.0)
    s2 = c.stamp(10_066, 500.9)          # arrived late, but captured 66 ms later
    s3 = c.stamp(10_133, 500.95)
    assert s2 - s1 == pytest.approx(0.066) and s3 - s2 == pytest.approx(0.067)
    assert c.summary()["source"] == "browser" and c.summary()["server_frames"] == 0


def test_frame_clock_falls_back_to_server_time_when_stamp_is_unusable():
    c = FrameClock()
    c.stamp(1000, 50.0)
    assert c.stamp(None, 50.1) == pytest.approx(50.1)
    assert c.stamp("abc", 50.2) == pytest.approx(50.2)
    assert c.stamp(float("nan"), 50.3) == pytest.approx(50.3)
    assert c.stamp(1000, 50.4) > 50.3                      # a stamp that goes backwards is not trusted
    s = c.summary()
    assert s["server_frames"] == 4 and s["source"] == "server"


def test_frame_clock_resyncs_after_a_long_freeze_and_never_goes_backwards():
    c = FrameClock()
    last = c.stamp(1000, 100.0)
    for i in range(1, 6):
        ts = c.stamp(1000 + i * 66, 100.0 + i * 0.07)
        assert ts > last
        last = ts
    ts = c.stamp(1000 + 6 * 66 + 30_000, 100.0 + 0.5)     # the browser clock jumped by 30 s
    assert ts > last and abs(ts - 100.5) < 0.01
    ts2 = c.stamp(1000 + 6 * 66 + 30_066, 100.57)
    assert ts2 - ts == pytest.approx(0.066, abs=0.02)


def test_blink_run_uses_capture_times_for_frame_rate_and_reports_source():
    clock = FakeClock(5000.0)
    det = FakeBlinkDetector(lambda: (True, 0.3))
    run = BlinkRun(det, total_seconds=60, clock=clock, analyzer=ImprovedBlinkAnalyzer())
    run.start()
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    jitter = [0.14, 0.02, 0.1, 0.0, 0.12, 0.03] * 5          # network / processing delay of each frame
    for i in range(30):
        clock.t = 5000.0 + i * 0.066 + jitter[i]               # when the frame ARRIVES
        run.process(frame, capture_ms=10_000 + i * 66)         # when it was CAPTURED
    assert run.quality.fps() == pytest.approx(1 / 0.066, rel=1e-6)   # arrival times would give a different figure
    run.stop()
    assert run.final["timing"]["source"] == "browser"
    assert run.final["signal"]["algorithm"] == "improved"


# ----------------------------------------------------------------------------- EAR helpers
def test_eye_aspect_ratio_and_mesh_ear():
    pts = {362: (0, 0), 385: (3, -3), 387: (7, -3), 263: (10, 0), 373: (7, 3), 380: (3, 3)}
    assert eye_aspect_ratio(pts, (362, 385, 387, 263, 373, 380)) == pytest.approx(0.6)
    assert eye_aspect_ratio(pts, (362, 385, 387, 362, 373, 380)) is None      # zero width
    assert eye_aspect_ratio({}, (1, 2, 3, 4, 5, 6)) is None
    assert mesh_ear(None) is None
    assert mesh_ear(np.zeros((478, 2))) is None


def test_precise_detector_does_not_round_landmarks(monkeypatch):
    try:
        import mediapipe  # noqa: F401
    except Exception:
        monkeypatch.setitem(sys.modules, "mediapipe", types.ModuleType("mediapipe"))
    from backend.services.precise_detector import PreciseEyeDetector
    from mediapipe_detector import MediaPipeEyeDetector

    W, H = 640, 480
    lms = [types.SimpleNamespace(x=0.0, y=0.0) for _ in range(478)]

    def put(i, px, py):
        lms[i] = types.SimpleNamespace(x=px / W, y=py / H)
    # right-eye set 362,385,387,263,373,380: width 40 px, lids 11.4 px apart (decimal positions)
    put(362, 300.0, 200.0); put(263, 340.0, 200.0)
    put(385, 310.0, 194.3); put(387, 330.0, 194.3)
    put(373, 330.0, 205.7); put(380, 310.0, 205.7)
    face = types.SimpleNamespace(landmark=lms)
    res = types.SimpleNamespace(multi_face_landmarks=[face])

    class FM:
        def process(self, rgb):
            return res
    precise = object.__new__(PreciseEyeDetector)
    precise.face_mesh, precise.right_eye_indices, precise.left_eye_indices = FM(), [362, 385, 387, 263, 373, 380], [33, 160, 158, 133, 153, 144]
    rounded = object.__new__(MediaPipeEyeDetector)
    rounded.face_mesh, rounded.right_eye_indices, rounded.left_eye_indices = FM(), precise.right_eye_indices, precise.left_eye_indices
    frame = np.zeros((H, W, 3), dtype=np.uint8)
    true_ear = 11.4 / 40.0
    e_new = precise.process_frame(frame)["right_ear"]
    e_old = rounded.process_frame(frame)["right_ear"]
    assert e_new == pytest.approx(true_ear, abs=1e-6)
    assert abs(e_old - true_ear) > 0.01                    # whole-pixel rounding moves the EAR


# ----------------------------------------------------------------------------- gaze
DT = 0.1


def frame_img():
    return np.zeros((480, 640, 3), dtype=np.uint8)


class Person:
    """Calibrates, then stays at the centre. Hooks let a test add a glitch or a blink."""

    def __init__(self, settle_lag=False, glitch=None, blink=None):
        self.ratio, self.prev, self.stim_since = 0.5, 0.5, None
        self.settle_lag, self.glitch, self.blink = settle_lag, glitch, blink
        self.last_stage = None
        self.closed = False

    def scene(self):
        return self.ratio

    def update(self, snap, now):
        self.closed = False
        st = snap["state"]
        if st == "CALIBRATION":
            stage = snap["calibration_stage"]
            target = {"LEFT": 0.25, "CENTER": 0.5, "RIGHT": 0.75, None: 0.5}[stage]
            if stage != self.last_stage:
                self.prev, self.last_stage = self.ratio, stage
            rem = snap["calibration_remaining_s"]
            lagging = self.settle_lag and rem is not None and rem > 2.5     # eye still travelling
            self.ratio = self.prev if lagging else target
        elif st == "STIMULUS":
            if self.stim_since is None:
                self.stim_since = now
            waited = now - self.stim_since
            self.ratio = 0.5
            if self.glitch and abs(waited - self.glitch["at"]) < DT / 2:
                self.ratio = self.glitch["ratio"]
            if self.blink and self.blink["from"] <= waited < self.blink["to"]:
                self.ratio, self.closed = self.blink["ratio"], True
        else:
            self.stim_since, self.ratio = None, 0.5


class BlinkyMesh(FakeFaceMesh):
    def __init__(self, person):
        super().__init__(person.scene)
        self.person = person

    def mesh_points(self, frame_bgr):
        pts = super().mesh_points(frame_bgr)
        if pts is not None and self.person.closed:
            for i in (160, 144, 158, 153, 385, 380, 387, 373):
                pts[i][1] = 300                                  # lids meet: EAR ~ 0
        return pts


def run_gaze(person, improved, trials=10, mesh_cls=None, max_seconds=200):
    clock = FakeClock()
    mesh = mesh_cls(person) if mesh_cls else FakeFaceMesh(person.scene)
    run = GazeRun(mesh, total_trials=trials, clock=clock, rng=random.Random(3), improved=improved)
    run.start()
    snap = run.snapshot()
    t0 = clock()
    while clock() - t0 < max_seconds and not snap["done"]:
        person.update(snap, clock())
        snap = run.process(frame_img())
        clock.advance(DT)
    return run, run.finish()


def test_gaze_calibration_ignores_the_first_moments_of_each_stage():
    new_run, _ = run_gaze(Person(settle_lag=True), True, trials=1)
    old_run, _ = run_gaze(Person(settle_lag=True), False, trials=1)
    assert new_run.center_thresh == pytest.approx(0.5, abs=1e-6)
    assert new_run.left_thresh == pytest.approx(0.25, abs=1e-6)
    assert abs(old_run.center_thresh - 0.5) > 0.02          # the original average is pulled by the travelling eye


def test_gaze_one_odd_frame_is_not_a_response():
    glitch = {"at": 0.4, "ratio": 0.9}
    _, new = run_gaze(Person(glitch=glitch), True, trials=3)
    _, old = run_gaze(Person(glitch=glitch), False, trials=3)
    assert len(old["reaction_times"]) >= 1                   # the original accepts the single frame
    assert new["reaction_times"] == [] and new["correct"] == 0


def test_gaze_frames_with_the_eye_shut_are_not_a_response_or_a_speed():
    blink = {"from": 0.4, "to": 0.8, "ratio": 0.95}          # iris landmarks jump while the lid closes
    p = Person(blink=blink)
    run, new = run_gaze(p, True, trials=3, mesh_cls=BlinkyMesh)
    assert new["reaction_times"] == []
    assert run.skipped_closed >= 3
    assert new["signal"]["blink_frames_skipped"] == run.skipped_closed
    # control: the same movement with the eye open IS accepted as a response
    p2 = Person(blink=blink)
    _, ctrl = run_gaze(p2, True, trials=3, mesh_cls=lambda person: FakeFaceMesh(person.scene))
    assert len(ctrl["reaction_times"]) >= 1


def test_gaze_real_movement_still_scores_like_before():
    class Mover(Person):
        def update(self, snap, now):
            super().update(snap, now)
            if snap["state"] == "STIMULUS" and now - self.stim_since >= 0.4:
                self.ratio = 0.2 if snap["stimulus"] == "LEFT" else 0.8
    for improved in (True, False):
        _, res = run_gaze(Mover(), improved)
        assert res["correct"] == 10 and res["trials"] == 10
        assert 0.3 <= res["avg_reaction_time"] <= 0.7
