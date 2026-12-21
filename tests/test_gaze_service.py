import random

import numpy as np

from backend.services.gaze_service import GazeRun, GAZE_MIN_RESPONSE_S
from tests.fakes import FakeClock, FakeFaceMesh

DT = 0.1


def frame(width=640):
    return np.zeros((480, width, 3), dtype=np.uint8)


class Participant:
    """Scripted person: follows the calibration prompts, then reacts to the stimulus."""

    def __init__(self, react_after=0.4, correct=True, face=True, reverse_calibration=False, never_responds=False):
        self.ratio = 0.5
        self.react_after = react_after
        self.correct = correct
        self.face = face
        self.reverse = reverse_calibration
        self.never = never_responds
        self.stim_since = None
        self.last_state = None

    def scene(self):
        return self.ratio if self.face else None

    def update(self, snap, clock_now):
        st = snap["state"]
        if st == "CALIBRATION":
            stage = snap["calibration_stage"]
            r = {"LEFT": 0.25, "CENTER": 0.5, "RIGHT": 0.75, None: 0.5}[stage]
            self.ratio = (1 - r) if self.reverse and stage in ("LEFT", "RIGHT") else r
        elif st == "STIMULUS":
            if self.stim_since is None:
                self.stim_since = clock_now
            waited = clock_now - self.stim_since
            side = snap["stimulus"]
            if self.never or waited < self.react_after:
                self.ratio = 0.5
            else:
                target = side if self.correct else ("LEFT" if side == "RIGHT" else "RIGHT")
                self.ratio = 0.2 if target == "LEFT" else 0.8
        else:
            self.stim_since = None
            self.ratio = 0.5


def run_session(p, max_seconds=200, total_trials=10, width=640):
    clock = FakeClock()
    mesh = FakeFaceMesh(p.scene)
    run = GazeRun(mesh, total_trials=total_trials, clock=clock, rng=random.Random(3))
    run.start()
    snap = run.snapshot()
    t0 = clock()
    snaps = []
    while clock() - t0 < max_seconds and not snap["done"]:
        p.update(snap, clock())
        snap = run.process(frame(width))
        snaps.append(snap)
        clock.advance(DT)
    return run, snap, snaps


def test_normal_participant_completes_ten_correct_trials():
    run, snap, snaps = run_session(Participant(react_after=0.4))
    assert snap["state"] == "FINISHED" and snap["done"]
    res = run.finish()
    assert res["trials"] == 10 and res["correct"] == 10
    assert res["accuracy"] == 100
    assert 0.3 <= res["avg_reaction_time"] <= 0.7
    assert res["score_info"]["available"] is True
    assert res["score_info"]["level"] in ("LOW", "MILD")
    assert res["events_summary"]["trials"] == 10 and res["events_summary"]["correct"] == 10


def test_calibration_walks_left_center_right_in_order():
    _, _, snaps = run_session(Participant())
    stages = [s["calibration_stage"] for s in snaps if s["calibration_stage"]]
    seen = []
    for s in stages:
        if not seen or seen[-1] != s:
            seen.append(s)
    assert seen == ["LEFT", "CENTER", "RIGHT"]


def test_stimulus_only_visible_while_state_is_stimulus():
    _, _, snaps = run_session(Participant())
    assert all((s["stimulus"] is not None) == (s["state"] == "STIMULUS") for s in snaps)
    assert {s["stimulus"] for s in snaps if s["stimulus"]} <= {"LEFT", "RIGHT"}


def test_wrong_direction_every_time_scores_zero_accuracy_and_high_risk():
    run, snap, _ = run_session(Participant(correct=False))
    res = run.finish()
    assert res["trials"] == 10 and res["correct"] == 0 and res["accuracy"] == 0
    assert res["score_info"]["breakdown"]["accuracy"] == 40.0


def test_missed_responses_time_out_and_count_as_incorrect_without_reaction_time():
    run, snap, _ = run_session(Participant(never_responds=True))
    res = run.finish()
    assert res["trials"] == 10 and res["correct"] == 0
    assert res["reaction_times"] == []
    assert res["avg_reaction_time"] == 0.0


def test_slow_reaction_raises_reaction_time_points():
    fast, _, _ = run_session(Participant(react_after=0.4))
    slow, _, _ = run_session(Participant(react_after=1.4))
    assert slow.finish()["score_info"]["breakdown"]["reaction_time"] > fast.finish()["score_info"]["breakdown"]["reaction_time"]


def test_losing_the_face_for_three_trials_stops_with_tracking_lost():
    p = Participant()
    clock = FakeClock()
    face_on = {"v": True}
    mesh = FakeFaceMesh(lambda: p.scene() if face_on["v"] else None)
    run = GazeRun(mesh, clock=clock, rng=random.Random(3))
    run.start()
    snap = run.snapshot()
    t0 = clock()
    while clock() - t0 < 200 and not snap["done"]:
        p.update(snap, clock())
        face_on["v"] = snap["state"] in ("CALIBRATION", "FIXATION")     # face disappears when a dot shows
        snap = run.process(frame())
        clock.advance(DT)
    assert snap["tracking_lost"] is True
    res = run.finish()
    assert res["no_face"] == 3 and res["trials"] == 0
    assert res["score_info"]["available"] is False


def test_reversed_calibration_is_rejected_and_restarted():
    run, snap, snaps = run_session(Participant(reverse_calibration=True), max_seconds=30)
    assert any(s["calibration_failed"] for s in snaps)
    assert all(s["state"] == "CALIBRATION" for s in snaps)             # never reaches the trials


def test_early_stop_with_few_trials_is_unavailable():
    run, snap, _ = run_session(Participant(), total_trials=3)
    res = run.finish()
    assert res["trials"] == 3
    assert res["score_info"]["available"] is False


def test_anticipatory_move_before_floor_is_ignored():
    p = Participant()
    run = GazeRun(FakeFaceMesh(p.scene), clock=FakeClock(), rng=random.Random(1))
    run.state = "STIMULUS"; run.active = True
    run.current_stimulus = "LEFT"; run.stimulus_time = 0.0
    assert run._response_step("CENTER", 0.0) is None
    assert run._response_step("LEFT", GAZE_MIN_RESPONSE_S / 2) is None     # too early
    assert run._response_step("LEFT", 0.5) is None                         # must return to centre first
    assert run._response_step("CENTER", 0.6) is None
    assert run._response_step("LEFT", 0.7) == "LEFT"


def test_saccade_speed_is_normalised_to_640_px_frame_width():
    def speeds(width):
        p = Participant(react_after=0.4)
        run, _, _ = run_session(p, width=width)
        return run.finish()["avg_saccade_speed"]
    # The fake landmarks are fixed pixels, so halving the frame width must double the normalised speed.
    assert abs(speeds(320) / speeds(640) - 2.0) < 1e-6


def test_fixation_wait_is_drawn_once_per_trial_between_1_5_and_2_5_seconds():
    p = Participant(react_after=0.2)
    run, _, snaps = run_session(p)
    waits = []
    start = None
    prev = None
    for i, s in enumerate(snaps):
        if s["state"] == "FIXATION" and prev != "FIXATION":
            start = i
        if s["state"] == "STIMULUS" and prev == "FIXATION" and start is not None:
            waits.append((i - start) * DT)
        prev = s["state"]
    assert waits and all(1.4 <= w <= 2.7 for w in waits)
