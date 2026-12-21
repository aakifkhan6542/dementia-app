"""Gaze test: server-side port of the desktop gaze experiment (gui_app.py).

The state machine, the iris-ratio maths, the calibration checks, the response rule and
the scoring input are copied from ``DementiaDetectionGUI`` (get_ratio,
_finalise_gaze_calibration, _classify_gaze, _gaze_response_step, gaze_capture_loop,
_complete_gaze_trial, finish_gaze_experiment). What changes is only where frames come
from (the browser camera) and where the dot is drawn (the browser).

States:  CALIBRATION -> FIXATION -> STIMULUS -> FIXATION ... -> FINISHED
         (or TRACKING_LOST after MAX_NO_FACE_TRIALS trials with no face)

Deliberate differences from the desktop code, both for the web setting:
  * The 1.5-2.5 s fixation wait is drawn once per trial. The desktop loop re-draws it on
    every frame, which makes the wait depend on the camera frame rate.
  * Saccade speed is measured in pixels of a 640-px-wide frame. The browser sends 640 px
    frames, and the value is rescaled if a different width ever arrives, so the
    300 px/s / 50 px/s anchors in scoring.py keep their meaning.
"""
import random
import time

import cv2
import numpy as np

from backend.services.signal_proc import FrameClock, mesh_ear
from backend.services.quality import QualityTracker, frame_stats, getter_from_landmarks
from backend.services.utils import to_jsonable
from crat_events import SessionEvents
from scoring import compute_gaze_score

# ---- constants, values as in gui_app.py ------------------------------------
GAZE_TRIAL_TIMEOUT_S = 3.0
MAX_NO_FACE_TRIALS = 3
GAZE_MIN_RESPONSE_S = 0.08
GAZE_CALIB_MIN_SPREAD = 0.04
GAZE_CALIB_FAIL_NOTICE_S = 3.0
CALIBRATION_STAGE_S = 3.0
STAGE_NAMES = ["LEFT", "CENTER", "RIGHT"]
FIXATION_RANGE_S = (1.5, 2.5)
REFERENCE_FRAME_WIDTH = 640.0

# ---- signal handling added on top of the desktop code (see backend/services/signal_proc.py) -----
CALIB_SETTLE_S = 0.7        # the first part of each calibration stage is the eye still travelling: not used
MAX_FRAME_GAP_S = 0.25      # speed is not computed across a longer pause between frames
BLINK_EAR_FRAC = 0.75       # a frame with the eye this much closer to shut than at calibration is skipped
CONFIRM_FRAMES = 2          # a response needs this many frames in a row looking the same way

RIGHT_IRIS = [469, 470, 471, 472]   # eye bounded by landmarks 33 / 133
LEFT_IRIS = [474, 475, 476, 477]    # eye bounded by landmarks 362 / 263


class GazeRun:
    def __init__(self, face_mesh, total_trials=10, clock=time.time, rng=None, improved=True):
        self.face_mesh = face_mesh
        self.improved = bool(improved)
        self.total_trials = int(total_trials)
        self.clock = clock
        self.rng = rng or random.Random()
        self.active = False
        self.finished = False
        self.result = None
        self.quality = QualityTracker(clock)
        self.frame_clock = FrameClock()
        self._reset_state()

    # ------------------------------------------------------------------ setup
    def _reset_state(self):
        self.state = "CALIBRATION"
        self.calib_stage = 0
        self.calib_data = {"LEFT": [], "CENTER": [], "RIGHT": []}
        self.stage_time = 0.0
        self.axis_sign = 1.0
        self.left_thresh = self.center_thresh = self.right_thresh = 0.0
        self.calib_fail_reason = None
        self.calib_fail_time = 0.0
        self.ref_ears = []
        self.ref_ear = None
        self.ratio_buf = []
        self.x_buf = []
        self.pending = None
        self.skipped_closed = 0
        self.trial_count = 0
        self.correct_trials = 0
        self.current_stimulus = None
        self.stimulus_time = 0.0
        self.fixation_time = 0.0
        self.fixation_wait = 2.0
        self.prev_eye_x = None
        self.prev_time = None
        self.trial_seen_center = False
        self.trial_face_seen = False
        self.trial_speed_start = 0
        self.current_gaze_dir = None
        self.last_reaction_time = None
        self.results = {
            "avg_reaction_time": 0.0, "avg_saccade_speed": 0.0, "accuracy": 0, "trials": 0,
            "reaction_times": [], "saccade_speeds": [], "v_peaks": [],
        }
        self.events = SessionEvents()

    def start(self):
        self._reset_state()
        self.quality = QualityTracker(self.clock)
        self.frame_clock = FrameClock()
        self.stage_time = self.clock()
        self.active = True
        self.finished = False
        self.result = None

    def close(self):
        try:
            self.face_mesh.close()
        except Exception:
            pass

    # ------------------------------------------------------------------ maths
    @staticmethod
    def get_ratio(mesh_points):
        """Iris position as a fraction of its own eye's width, averaged over both eyes."""
        left_center = np.mean(mesh_points[LEFT_IRIS], axis=0)
        right_center = np.mean(mesh_points[RIGHT_IRIS], axis=0)
        right_ratio = (right_center[0] - mesh_points[33][0]) / (mesh_points[133][0] - mesh_points[33][0] + 1e-6)
        left_ratio = (left_center[0] - mesh_points[362][0]) / (mesh_points[263][0] - mesh_points[362][0] + 1e-6)
        return (left_ratio + right_ratio) / 2

    def _finalise_calibration(self):
        """Turn calibration samples into g_L, g_C, g_R. Returns None if usable, else the reason."""
        data = self.calib_data
        if not all(len(data[k]) > 0 for k in ("LEFT", "CENTER", "RIGHT")):
            return "no face detected in a stage"
        agg = np.median if self.improved else np.mean      # the median is not pulled by a stray sample
        g_l = float(agg(data["LEFT"]))
        g_c = float(agg(data["CENTER"]))
        g_r = float(agg(data["RIGHT"]))
        self.axis_sign = 1.0 if g_r >= g_l else -1.0
        if self.axis_sign < 0:
            # The frame is mirrored, so a correct calibration reads RIGHT larger.
            return "LEFT/RIGHT reversed"
        g_l, g_c, g_r = (self.axis_sign * g for g in (g_l, g_c, g_r))
        if not (g_l < g_c < g_r):
            return "LEFT/CENTER/RIGHT not in order"
        if (g_r - g_l) < GAZE_CALIB_MIN_SPREAD:
            return f"left-right spread {g_r - g_l:.3f} too small"
        self.left_thresh, self.center_thresh, self.right_thresh = g_l, g_c, g_r
        return None

    def _restart_calibration(self, now):
        self.calib_stage = 0
        self.calib_data = {"LEFT": [], "CENTER": [], "RIGHT": []}
        self.ref_ears = []
        self.stage_time = now
        self.calib_fail_reason = None

    def _classify(self, ratio):
        u = self.axis_sign * ratio
        if u < (self.left_thresh + self.center_thresh) / 2:
            return "LEFT"
        if u > (self.right_thresh + self.center_thresh) / 2:
            return "RIGHT"
        return "CENTER"

    def _response_step(self, gaze_dir, elapsed):
        """A response is a CENTER -> lateral transition at or after GAZE_MIN_RESPONSE_S."""
        if gaze_dir == "CENTER":
            self.trial_seen_center = True
            return None
        if not self.trial_seen_center:
            return None
        self.trial_seen_center = False
        if elapsed < GAZE_MIN_RESPONSE_S:
            return None
        return gaze_dir

    def _confirmed_response(self, gaze_dir, elapsed):
        """A response needs CONFIRM_FRAMES frames in a row looking the same way after the centre.

        The reaction time is the time of the FIRST of those frames. Returns (response, reaction, responded).
        """
        if self.pending is not None:
            direction, t_first, count = self.pending
            if gaze_dir == direction:
                count += 1
                if count >= CONFIRM_FRAMES:
                    self.pending = None
                    return direction, t_first, True
                self.pending = (direction, t_first, count)
                return None, None, False
            self.pending = None                 # it did not hold: ignore it
        moved = self._response_step(gaze_dir, elapsed)
        if moved is None:
            return None, None, False
        if CONFIRM_FRAMES <= 1:
            return moved, elapsed, True
        self.pending = (moved, elapsed, 1)
        return None, None, False

    # ------------------------------------------------------------------ frames
    def process(self, frame_bgr, capture_ms=None):
        """Feed one camera frame (un-mirrored, as the camera delivers it). Returns the UI state.

        capture_ms is the browser's capture time; when it is usable it replaces the arrival time."""
        if not self.active or self.state in ("FINISHED", "TRACKING_LOST"):
            return self.snapshot(face=None)

        now = self.frame_clock.stamp(capture_ms, self.clock()) if self.improved else self.clock()
        frame = cv2.flip(frame_bgr, 1)                      # gaze_capture_loop mirrors the feed
        w = frame.shape[1]
        mesh = self.face_mesh.mesh_points(frame)
        self._measure_quality(frame, mesh, now)

        if self.state == "CALIBRATION":
            self._step_calibration(mesh, now)
        elif self.state == "FIXATION":
            if now - self.fixation_time > self.fixation_wait:
                self.current_stimulus = self.rng.choice(["LEFT", "RIGHT"])
                self.stimulus_time = now
                self.trial_speed_start = len(self.results["saccade_speeds"])
                self.prev_eye_x = None
                self.prev_time = None
                self.ratio_buf, self.x_buf, self.pending = [], [], None
                self.trial_face_seen = False
                self.trial_seen_center = False
                self.state = "STIMULUS"
        elif self.state == "STIMULUS":
            self._step_stimulus(mesh, now, w)

        return self.snapshot(face=mesh is not None, now=now)

    def _step_calibration(self, mesh, now):
        if self.calib_fail_reason is not None:
            if now - self.calib_fail_time > GAZE_CALIB_FAIL_NOTICE_S:
                self._restart_calibration(now)
        elif self.calib_stage < 3:
            direction = STAGE_NAMES[self.calib_stage]
            settled = (not self.improved) or (now - self.stage_time >= CALIB_SETTLE_S)
            if mesh is not None and settled:
                self.calib_data[direction].append(self.get_ratio(mesh))
            if mesh is not None and self.improved:
                ear = mesh_ear(mesh)
                if ear is not None:
                    self.ref_ears.append(ear)
            if now - self.stage_time > CALIBRATION_STAGE_S:
                self.calib_stage += 1
                self.stage_time = now
        else:
            reason = self._finalise_calibration()
            if reason is None and self.ref_ears:
                ref = float(np.median(self.ref_ears))
                self.ref_ear = ref if 0.12 <= ref <= 0.6 else None     # an implausible value switches the check off
            if reason is not None:
                self.calib_fail_reason = reason
                self.calib_fail_time = now
            else:
                self.state = "FIXATION"
                self.fixation_time = now
                self.fixation_wait = self.rng.uniform(*FIXATION_RANGE_S)

    @staticmethod
    def _median3(buf, value):
        buf.append(value)
        del buf[:-3]
        return float(np.median(buf))

    def _eye_closing(self, mesh):
        """True when the eyelid is closing or shut, so the iris landmarks cannot be trusted."""
        if not self.improved or self.ref_ear is None:
            return False
        ear = mesh_ear(mesh)
        return ear is not None and ear < BLINK_EAR_FRAC * self.ref_ear

    def _step_stimulus(self, mesh, now, frame_width):
        response = None
        reaction = None
        responded = False
        if mesh is not None:
            self.trial_face_seen = True
            if self._eye_closing(mesh):
                # a blink: not a movement, not a response. Start speed again after the eye re-opens.
                self.skipped_closed += 1
                self.prev_eye_x = None
                self.prev_time = None
                self.pending = None
            else:
                ratio = self.get_ratio(mesh)
                scale = REFERENCE_FRAME_WIDTH / float(frame_width)
                eye_x = float(np.mean([mesh[474][0], mesh[469][0]])) * scale
                if self.improved:
                    ratio = self._median3(self.ratio_buf, ratio)       # one odd frame cannot flip the direction
                    eye_x = self._median3(self.x_buf, eye_x)
                gaze_dir = self._classify(ratio)
                if self.prev_eye_x is not None:
                    dt = now - self.prev_time
                    if dt > 0 and (not self.improved or dt <= MAX_FRAME_GAP_S):
                        self.results["saccade_speeds"].append(abs(eye_x - self.prev_eye_x) / dt)
                self.prev_eye_x = eye_x
                self.prev_time = now
                self.current_gaze_dir = gaze_dir
                elapsed = now - self.stimulus_time
                if self.improved:
                    response, reaction, responded = self._confirmed_response(gaze_dir, elapsed)
                else:
                    moved = self._response_step(gaze_dir, elapsed)
                    if moved is not None:
                        response, reaction, responded = moved, elapsed, True

        timed_out = (not responded) and (now - self.stimulus_time) >= GAZE_TRIAL_TIMEOUT_S
        if responded or timed_out:
            self._complete_trial(response, reaction if responded else None,
                                 face_seen=self.trial_face_seen, now=now)

    def _complete_trial(self, response, reaction, *, face_seen, now):
        """Close one trial: correct, incorrect or timed out."""
        if response is None and not face_seen:
            missed = self.results.get("no_face", 0) + 1
            self.results["no_face"] = missed
            if missed >= MAX_NO_FACE_TRIALS:
                self.state = "TRACKING_LOST"
                self.active = False
            else:
                self.state = "FIXATION"
                self.fixation_time = now
                self.fixation_wait = self.rng.uniform(*FIXATION_RANGE_S)
            self.current_stimulus = None
            return

        if reaction is not None:
            self.results["reaction_times"].append(reaction)
            self.last_reaction_time = reaction

        self.trial_count += 1
        if response is not None and response == self.current_stimulus:
            self.correct_trials += 1

        tslice = self.results["saccade_speeds"][self.trial_speed_start:]
        v_peak = max(tslice) if tslice else 0.0
        self.results["v_peaks"].append(v_peak)
        self.events.log_trial(self.current_stimulus, response, v_peak)
        self.current_stimulus = None

        if self.trial_count >= self.total_trials:
            self.state = "FINISHED"
            self.active = False
        else:
            self.state = "FIXATION"
            self.fixation_time = now
            self.fixation_wait = self.rng.uniform(*FIXATION_RANGE_S)

    # ------------------------------------------------------------------ outputs
    def _measure_quality(self, frame, mesh, now):
        """Picture-quality bookkeeping. Must never interfere with the test itself."""
        try:
            h, w = frame.shape[:2]
            self.quality.add(frame_stats(frame, getter_from_landmarks(mesh, w, h)), mesh is not None, now)
        except Exception:
            pass

    def snapshot(self, face=None, now=None):
        now = self.clock() if now is None else now
        stage = None
        remaining = None
        if self.state == "CALIBRATION" and self.calib_fail_reason is None and self.calib_stage < 3:
            stage = STAGE_NAMES[self.calib_stage]
            remaining = max(0.0, CALIBRATION_STAGE_S - (now - self.stage_time))
        return to_jsonable({
            "active": self.active,
            "state": self.state,
            "done": self.state in ("FINISHED", "TRACKING_LOST"),
            "tracking_lost": self.state == "TRACKING_LOST",
            "calibration_stage": stage,
            "calibration_remaining_s": None if remaining is None else round(remaining, 2),
            "calibration_failed": self.calib_fail_reason,
            "stimulus": self.current_stimulus if self.state == "STIMULUS" else None,
            "trial": self.trial_count,
            "total_trials": self.total_trials,
            "no_face_trials": self.results.get("no_face", 0),
            "face_detected": face,
            "last_reaction_time": self.last_reaction_time,
            "quality": self.quality.live(),
        })

    def finish(self):
        """finish_gaze_experiment: compile averages and the 0-100 gaze score. Idempotent."""
        if self.finished:
            return self.result
        self.active = False
        r = self.results
        rt, ss = r["reaction_times"], r["saccade_speeds"]
        r["avg_reaction_time"] = float(np.mean(rt)) if rt else 0.0
        r["avg_saccade_speed"] = float(np.mean(ss)) if ss else 0.0
        r["accuracy"] = (self.correct_trials / max(1, self.trial_count)) * 100
        r["trials"] = self.trial_count
        score = compute_gaze_score(r)
        r["score"] = score["score"] if score["available"] else None
        r["level"] = score["level"]
        self.finished = True
        self.result = to_jsonable({
            "avg_reaction_time": r["avg_reaction_time"],
            "avg_saccade_speed": r["avg_saccade_speed"],
            "accuracy": r["accuracy"],
            "trials": r["trials"],
            "correct": self.correct_trials,
            "no_face": r.get("no_face", 0),
            "tracking_lost": self.state == "TRACKING_LOST",
            "reaction_times": r["reaction_times"],
            "v_peaks": r["v_peaks"],
            "events_summary": self.events.summary(),
            "quality": self.quality.summary(),
            "signal": {"algorithm": "improved" if self.improved else "crat",
                       "blink_frames_skipped": self.skipped_closed,
                       "timing": self.frame_clock.summary() if self.improved else {"source": "server"}},
            "score_info": score,
        })
        return self.result
