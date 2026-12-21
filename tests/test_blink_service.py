import numpy as np

from backend.services.blink_service import BlinkRun
from tests.fakes import FakeBlinkDetector, FakeClock

FRAME = np.zeros((480, 640, 3), dtype=np.uint8)
DT = 0.1


def run_test(blink_times, closed_for=0.2, duration=62.0, open_ear=0.32, closed_ear=0.12, face=lambda t: True):
    """Simulate a recording. blink_times are seconds from the start (after the 5 s calibration)."""
    clock = FakeClock()
    state = {"ear": open_ear, "face": True}
    det = FakeBlinkDetector(lambda: (state["face"], state["ear"]))
    run = BlinkRun(det, total_seconds=60.0, clock=clock)
    run.start()
    t0 = clock()
    last = None
    while clock() - t0 < duration:
        t = clock() - t0
        closed = any(b <= t < b + closed_for for b in blink_times)
        state["ear"] = closed_ear if closed else open_ear
        state["face"] = face(t)
        last = run.process(FRAME)
        clock.advance(DT)
    run.stop()
    return run, last


def test_regular_blinking_gives_normal_rate_and_low_score():
    times = [6 + 3.5 * i for i in range(16)]           # 16 blinks inside the 55 s window
    run, last = run_test(times)
    res = run.final
    assert res["completed"] is True
    assert last["done"] is True and last["auto_stopped"] is True
    assert res["total_blinks"] == 16
    assert 12 <= res["blink_rate"] <= 25
    assert res["risk_score"] < 20 and res["risk_level"] == "LOW"
    assert res["measurement_window_s"] >= 44           # MIN_BLINK_WINDOW_S in dementia_analyzer


def test_calibration_reports_progress_then_completes():
    clock = FakeClock()
    det = FakeBlinkDetector(lambda: (True, 0.32))
    run = BlinkRun(det, clock=clock)
    run.start()
    s = run.process(FRAME)
    assert s["calibrated"] is False
    for _ in range(60):
        clock.advance(DT)
        s = run.process(FRAME)
    assert s["calibrated"] is True


def test_long_closure_counts_as_micro_sleep():
    clock = FakeClock()
    state = {"ear": 0.32}
    run = BlinkRun(FakeBlinkDetector(lambda: (True, state["ear"])), clock=clock)
    run.start()
    t0 = clock()
    while clock() - t0 < 62:
        t = clock() - t0
        state["ear"] = 0.1 if (20 <= t < 20.9) else 0.32      # one 0.9 s closure
        run.process(FRAME)
        clock.advance(DT)
    run.stop()
    assert run.final["micro_sleeps"] >= 1
    assert run.final["score_breakdown"]["micro_sleeps"] > 0


def test_stopping_early_is_not_scored():
    clock = FakeClock()
    run = BlinkRun(FakeBlinkDetector(lambda: (True, 0.32)), clock=clock)
    run.start()
    for _ in range(200):                                # 20 s
        run.process(FRAME)
        clock.advance(DT)
    result = run.stop()
    assert result["completed"] is False
    assert result["risk_score"] is None
    assert run.finished and not run.active


def test_no_face_frames_are_ignored_and_reported():
    run, last = run_test([], face=lambda t: False, duration=20)
    assert run.frames_with_face == 0
    assert run.final["completed"] is False


def test_stop_is_idempotent_and_frames_after_stop_do_nothing():
    run, _ = run_test([6 + 3.5 * i for i in range(10)])
    first = run.final
    n = run.analyzer.blink_count
    run.process(FRAME)
    assert run.stop() is first
    assert run.analyzer.blink_count == n


def test_slow_blinking_raises_the_score():
    run, _ = run_test([10, 40])                         # ~2 blinks/min
    assert run.final["blink_rate"] < 12
    assert run.final["score_breakdown"]["blink_rate"] > 15
