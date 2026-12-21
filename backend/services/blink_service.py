"""Blink test: server-side counterpart of the desktop 'Eye / Blink' page.

Frames arrive from the browser camera. Each one goes through the same pipeline as
gui_adapter.GUIDementiaAnalyser.process_frame:

    MediaPipeEyeDetector.process_frame  ->  EAR (left, right)
    DementiaAnalyzer.detect_blink       ->  calibration, blinks, partial blinks, micro-sleeps
    DementiaAnalyzer.calculate_dementia_risk  ->  0-100 blink score

The test lasts 60 s: 5 s EAR calibration plus a 55 s measurement window.
"""
import time

import numpy as np

from backend.services.signal_proc import FrameClock
from backend.services.quality import QualityTracker, frame_stats, getter_from_landmarks
from backend.services.utils import downsample, to_jsonable
from dementia_analyzer import DementiaAnalyzer


class BlinkRun:
    def __init__(self, detector, total_seconds=60.0, clock=time.time, analyzer=None, warmup_s=0.0, context="standalone"):
        self.detector = detector
        self.total_seconds = float(total_seconds)
        self.warmup_s = max(0.0, float(warmup_s))
        self.context = context                      # "standalone" (own 1-minute test) or "voice" (measured during the voice task)
        self.warmup_frames = 0
        self.clock = clock
        self.analyzer = analyzer or DementiaAnalyzer(window_size=60)
        self.quality = QualityTracker(clock)
        self.frame_clock = FrameClock()
        self.started_at = None
        self.active = False
        self.finished = False
        self.auto_stopped = False
        self.frames_received = 0
        self.frames_with_face = 0
        self.last_ear = None
        self.final = None

    # ------------------------------------------------------------------ lifecycle
    def start(self):
        self.analyzer.reset()                       # GUIDementiaAnalyser.start_session
        self.quality = QualityTracker(self.clock)
        self.frame_clock = FrameClock()
        self.started_at = self.clock()
        self.active = True
        self.finished = False
        self.auto_stopped = False
        self.frames_received = 0
        self.frames_with_face = 0
        self.warmup_frames = 0
        self.last_ear = None
        self.final = None

    def stop(self):
        """Stop the test and freeze the result. Safe to call more than once."""
        if self.active:
            self.analyzer.check_measurement_window()   # GUIDementiaAnalyser.stop_session
            self.active = False
        if not self.finished:
            self.finished = True
            self.final = self.metrics()
        return self.final

    def close(self):
        try:
            self.detector.close()
        except Exception:
            pass

    # ------------------------------------------------------------------ frames
    def process(self, frame_bgr, capture_ms=None):
        """Feed one frame. Returns the live state for the UI.

        capture_ms is the browser's capture time; when it is usable it replaces the arrival time."""
        if not self.active:
            return self.state(blink=False)
        now = self.frame_clock.stamp(capture_ms, self.clock())
        if now - self.started_at >= self.total_seconds:
            # gui_app.update_metrics_loop: auto-stop after 60 s
            self.auto_stopped = True
            self.stop()
            return self.state(blink=False)

        self.frames_received += 1
        blink = False
        result = self.detector.process_frame(frame_bgr)
        self._measure_quality(frame_bgr, result, now)
        in_warmup = (now - self.started_at) < self.warmup_s
        if result.get("face_detected"):
            self.frames_with_face += 1
            left, right = result["left_ear"], result["right_ear"]
            self.last_ear = (left + right) / 2.0
            if in_warmup:
                self.warmup_frames += 1              # the first seconds are not measured
            else:
                blink = bool(self.analyzer.detect_blink(left, right, timestamp=now))
        else:
            self.last_ear = None
        return self.state(blink=blink, face=bool(result.get("face_detected")), now=now)

    def _measure_quality(self, frame_bgr, result, now):
        """Picture-quality bookkeeping. Must never interfere with the test itself."""
        try:
            h, w = frame_bgr.shape[:2]
            get_xy = getter_from_landmarks(result.get("face_landmarks"), w, h)
            self.quality.add(frame_stats(frame_bgr, get_xy), bool(result.get("face_detected")), now)
        except Exception:
            pass

    def state(self, blink=False, face=None, now=None):
        now = self.clock() if now is None else now
        a = self.analyzer
        cal = a.get_calibration_status()
        elapsed = (now - self.started_at) if self.started_at is not None else 0.0
        window = a.measurement_window()
        return to_jsonable({
            "active": self.active,
            "done": self.finished,
            "auto_stopped": self.auto_stopped,
            "context": self.context,
            "warming_up": bool(self.active and elapsed < self.warmup_s),
            "elapsed_s": round(min(elapsed, self.total_seconds), 2),
            "total_s": self.total_seconds,
            "face_detected": face,
            "quality": self.quality.live(),
            "ear": None if self.last_ear is None else round(self.last_ear, 4),
            "blink": blink,
            "total_blinks": a.blink_count,
            "blink_rate": round(a.calculate_blink_rate(), 2),
            "calibrated": a.is_calibrated,
            "calibration_progress": cal.get("progress", 0.0),
            "calibration_remaining_s": cal.get("remaining_seconds", 0.0),
            "window_s": None if window is None else round(window, 2),
            "frames_received": self.frames_received,
            "frames_with_face": self.frames_with_face,
        })

    # ------------------------------------------------------------------ results
    def metrics(self):
        """Mirror of GUIDementiaAnalyser.get_metrics, made JSON friendly."""
        a = self.analyzer
        stats = a.get_session_stats()
        risk = a.calculate_dementia_risk()
        t0 = a.window_start if a.window_start is not None else (
            a.ear_history[0]["timestamp"] if a.ear_history else 0.0)
        ear_series = [[round(e["timestamp"] - t0, 2), round(e["ear"], 4)] for e in a.ear_history]
        blink_ts = [b["timestamp"] for b in a.blink_history]
        blink_var = float(np.var(np.diff(blink_ts))) if len(blink_ts) >= 2 else 0.0
        return to_jsonable({
            "completed": risk["risk_score"] is not None,
            "context": self.context,
            "warmup_s": self.warmup_s,
            "warmup_frames": self.warmup_frames,
            "quality": self.quality.summary(),
            "risk_score": risk["risk_score"],
            "risk_level": risk["risk_level"],
            "risk_factors": risk["risk_factors"],
            "score_breakdown": risk.get("score_breakdown", {}),
            "blink_rate": stats["blink_rate"],
            "blink_variance": blink_var,
            "total_blinks": stats["total_blinks"],
            "avg_ear": stats["avg_ear"],
            "measurement_window_s": stats["measurement_window_s"],
            "session_duration": stats["session_duration"],
            "partial_blinks": len(a.partial_blinks),
            "micro_sleeps": len(a.micro_sleeps),
            "baseline_ear": a.baseline_ear,
            "ear_threshold": a.ear_threshold,
            "events_summary": stats.get("events_summary", {}),
            "ear_series": downsample(ear_series, 400),
            "blink_times": [round(t - t0, 2) for t in blink_ts],
            "timing": self.frame_clock.summary(),
            "signal": a.extra_summary() if hasattr(a, "extra_summary") else {"algorithm": "crat"},
            "frames_received": self.frames_received,
            "frames_with_face": self.frames_with_face,
        })
