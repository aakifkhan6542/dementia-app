"""Signal handling that sits in front of, or beside, the original CRAT eye algorithms.

Nothing here changes the CRAT scoring maths (core/scoring.py, the blink score in
core/dementia_analyzer.py). It changes what goes INTO that maths, so that camera noise,
tracking gaps and network timing are not mistaken for eye behaviour:

  * FrameClock            uses the time the browser captured each frame instead of the time the
                          server received it (arrival time includes network and processing jitter).
  * ImprovedBlinkAnalyzer a drop-in DementiaAnalyzer with
                            - a baseline that follows slow changes (posture, lighting), limited to
                              +-25 % of the calibrated value so drowsiness cannot hide itself,
                            - separate close and re-open levels (hysteresis), so an EAR value
                              hovering at the threshold is one blink and not a chatter of many,
                            - tracking gaps (no face, frames missing) that never count as a blink and
                              are left out of the time the blink rate is divided by,
                            - an "insufficient data" result when the face was seen for too little
                              of the window.
  * eye_aspect_ratio      EAR from landmark coordinates (used to ignore frames where the eyelid is
                          closing during the gaze test, because the iris landmarks jump then).

All limits below are rule-of-thumb values. They have not been tuned on patient data.
"""
import time
from collections import deque

import numpy as np

from dementia_analyzer import DementiaAnalyzer, MIN_BLINK_WINDOW_S


# ----------------------------------------------------------------------------- frame clock
class FrameClock:
    """Maps browser capture times onto the server clock.

    The browser sends ``performance.now()`` (milliseconds) taken when the picture was grabbed.
    The first frame fixes the offset between the two clocks. After that a frame is stamped with
    capture_time + offset. If a stamp is unusable (missing, not a number, not moving forward, or
    more than ``MAX_SKEW_S`` away from the server clock, for example after the tab was frozen),
    the server time is used and the offset is set again.
    """
    MAX_SKEW_S = 1.0

    def __init__(self):
        self.offset = None
        self.last = None
        self.used_client = 0
        self.used_server = 0

    def stamp(self, client_ms, server_now):
        ts = None
        try:
            t = float(client_ms) / 1000.0
            if not np.isfinite(t):
                raise ValueError
        except (TypeError, ValueError):
            t = None
        if t is not None:
            if self.offset is None:
                self.offset = server_now - t
            ts = t + self.offset
            if abs(ts - server_now) > self.MAX_SKEW_S or (self.last is not None and ts <= self.last):
                self.offset = server_now - t
                ts = None
        if ts is None:
            ts = server_now if (self.last is None or server_now > self.last) else self.last + 1e-3
            self.used_server += 1
        else:
            self.used_client += 1
        self.last = ts
        return ts

    def summary(self):
        total = self.used_client + self.used_server
        return {"source": "browser" if total and self.used_client >= self.used_server else "server",
                "client_frames": self.used_client, "server_frames": self.used_server}


# ----------------------------------------------------------------------------- EAR
RIGHT_EYE_EAR = (362, 385, 387, 263, 373, 380)
LEFT_EYE_EAR = (33, 160, 158, 133, 153, 144)


def eye_aspect_ratio(points, ids):
    """Standard six-point EAR from an (N, 2) landmark array, or None if it cannot be computed."""
    try:
        p = [np.asarray(points[i], dtype=float) for i in ids]
    except (IndexError, KeyError, TypeError, ValueError):
        return None
    h = np.linalg.norm(p[0] - p[3])
    if not np.isfinite(h) or h < 1e-6:
        return None
    return float((np.linalg.norm(p[1] - p[5]) + np.linalg.norm(p[2] - p[4])) / (2.0 * h))


def mesh_ear(points):
    """Average EAR of both eyes from a landmark array, or None."""
    if points is None:
        return None
    vals = [eye_aspect_ratio(points, ids) for ids in (RIGHT_EYE_EAR, LEFT_EYE_EAR)]
    vals = [v for v in vals if v is not None]
    return float(np.mean(vals)) if vals else None


# ----------------------------------------------------------------------------- blink analyser
class ImprovedBlinkAnalyzer(DementiaAnalyzer):
    """DementiaAnalyzer with the input handling described in the module docstring.

    Public attributes and methods used elsewhere (blink_count, blink_history, micro_sleeps,
    partial_blinks, baseline_ear, ear_threshold, window_start/end, events, calculate_*, get_*)
    keep their meaning, so BlinkRun, the scoring code and the report need no changes.
    """
    CLOSE_FRAC = 0.75            # closed below this share of the baseline EAR (CRAT: 0.85, no re-open level)
    OPEN_FRAC = 0.85             # open again above this share
    MAX_GAP_S = 0.30             # a longer pause between samples is a tracking gap
    BASELINE_WINDOW_S = 12.0
    BASELINE_EVERY_S = 1.0
    BASELINE_MIN_SAMPLES = 20
    BASELINE_CLAMP = 0.25
    MIN_VALID_SHARE = 0.75       # share of the window the face must have been tracked

    def __init__(self, window_size=60):
        super().__init__(window_size)
        self._init_extra()

    def _init_extra(self):
        self._recent = deque()
        self._last_ts = None
        self._last_update = None
        self._cal_baseline = None
        self.valid_time = 0.0
        self.gap_count = 0
        self.gap_time = 0.0

    def reset(self):
        super().reset()
        self._init_extra()

    # -- helpers
    def _break(self):
        """A tracking gap: forget the half-finished eye movement without counting it."""
        self.previous_state = None
        self.current_blink_start = None
        self.in_dip = False

    def _update_baseline(self, ts):
        if self._last_update is not None and ts - self._last_update < self.BASELINE_EVERY_S:
            return
        self._last_update = ts
        if len(self._recent) < self.BASELINE_MIN_SAMPLES:
            return
        vals = np.sort(np.fromiter((e for _, e in self._recent), dtype=float))
        new = float(np.median(vals[int(len(vals) * 0.2):]))
        lo, hi = self._cal_baseline * (1 - self.BASELINE_CLAMP), self._cal_baseline * (1 + self.BASELINE_CLAMP)
        self.baseline_ear = min(max(new, lo), hi)
        self.ear_threshold = self.baseline_ear * self.CLOSE_FRAC

    # -- main entry
    def detect_blink(self, ear_left, ear_right, timestamp=None):
        ts = time.time() if timestamp is None else timestamp
        try:
            ear = (float(ear_left) + float(ear_right)) / 2.0
        except (TypeError, ValueError):
            ear = float("nan")
        if not np.isfinite(ear) or ear <= 0.0:
            if self.is_calibrated:
                self.gap_count += 1
                self._break()
            return False

        if not self.is_calibrated:
            return self._calibrate(ear, ear_left, ear_right, ts)

        self.window_end = ts
        self.ear_history.append({"timestamp": ts, "ear": ear, "left": ear_left, "right": ear_right})

        if self._last_ts is not None:
            dt = ts - self._last_ts
            if dt > self.MAX_GAP_S:
                self.gap_count += 1
                self.gap_time += dt
                self._break()
            elif dt > 0:
                self.valid_time += dt
        self._last_ts = ts

        # hysteresis: once closed, the eye counts as open again only above the higher level
        open_level = self.baseline_ear * self.OPEN_FRAC
        if self.previous_state == "closed":
            current = "open" if ear > open_level else "closed"
        else:
            current = "closed" if ear < self.ear_threshold else "open"

        if current == "open":
            self._recent.append((ts, ear))
            while self._recent and ts - self._recent[0][0] > self.BASELINE_WINDOW_S:
                self._recent.popleft()
            self._update_baseline(ts)

        blink = False
        if self.previous_state == "open" and current == "closed":
            blink = True
            self.blink_count += 1
            self.blink_frames.append(ts)
            self.blink_history.append({"timestamp": ts, "ear": ear})
            self.in_dip = False
            self.current_blink_start = ts
        elif self.previous_state == "closed" and current == "open":
            if self.current_blink_start is not None:
                duration = ts - self.current_blink_start
                if duration >= 0.5:
                    self.micro_sleeps.append({"start": self.current_blink_start, "end": ts, "duration": duration})
                    self.events.log_microsleep(self.current_blink_start - self.session_start, duration)
                self.current_blink_start = None

        if not blink:
            self._partial(ear, current, ts)
        self.previous_state = current
        return blink

    def _calibrate(self, ear, left, right, ts):
        if self.calibration_start_time is None:
            self.calibration_start_time = ts
        if ts - self.calibration_start_time < self.calibration_duration:
            self.calibration_samples.append(ear)
            self.ear_history.append({"timestamp": ts, "ear": ear, "left": left, "right": right})
            return False
        samples = sorted(self.calibration_samples) or [ear]
        self.baseline_ear = float(np.median(samples[int(len(samples) * 0.2):]))
        self._cal_baseline = self.baseline_ear
        self.ear_threshold = self.baseline_ear * self.CLOSE_FRAC
        self.is_calibrated = True
        self.window_start = ts
        # the sample that ends calibration is the first measured one
        return self.detect_blink(left, right, timestamp=ts)

    def _partial(self, ear, current, ts):
        """Partial blinks: same relative rule as CRAT, on this analyser's thresholds."""
        start = self.ear_threshold + (self.baseline_ear - self.ear_threshold) * 0.4
        if ear < start and not self.in_dip and current == "open":
            self.in_dip = True
            self.current_dip_min_ear = ear
        elif self.in_dip:
            if ear < self.current_dip_min_ear:
                self.current_dip_min_ear = ear
            if ear > start:
                self.in_dip = False
                if self.current_dip_min_ear < self.ear_threshold + (self.baseline_ear - self.ear_threshold) * 0.2:
                    self.partial_blinks.append({"timestamp": ts - 0.2, "min_ear": self.current_dip_min_ear})
                    self.events.log_partial_blink((ts - 0.2) - self.session_start)

    # -- measurement window and rate use only the time the face was tracked
    def tracked_share(self):
        window = self.measurement_window()
        if not window or window <= 0:
            return None
        return min(1.0, self.valid_time / window)

    def has_valid_blink_measurement(self):
        if not super().has_valid_blink_measurement():
            return False
        share = self.tracked_share()
        return share is not None and share >= self.MIN_VALID_SHARE

    def calculate_blink_rate(self):
        if self.valid_time < 1.0:
            return 0.0
        return (self.blink_count / self.valid_time) * 60.0

    def extra_summary(self):
        share = self.tracked_share()
        return {"algorithm": "improved", "valid_time_s": round(self.valid_time, 2),
                "tracked_share": None if share is None else round(share, 3),
                "tracking_gaps": self.gap_count, "gap_time_s": round(self.gap_time, 2)}


__all__ = ["FrameClock", "ImprovedBlinkAnalyzer", "eye_aspect_ratio", "mesh_ear", "MIN_BLINK_WINDOW_S"]
