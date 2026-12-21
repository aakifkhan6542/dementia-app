"""Picture-quality checks for the camera tests (glare on glasses, dark or washed-out picture,
blur, face not in view, low frame rate).

These are NOT part of the original CRAT algorithms. They only measure how trustworthy a
run is, so the app can warn the person while the test is running and flag (or leave out)
a score that was measured on a poor picture. The thresholds below are starting values
chosen from general camera behaviour and must be tuned on real recordings.

Glasses are not detected automatically (no reliable way from a webcam). What actually
harms the result is glare on the lenses and a dark picture, so those are what is measured.
"""
from collections import deque

import cv2
import numpy as np

# Landmark sets around each eye (MediaPipe Face Mesh numbering, same indices the blink
# detector and the gaze test already use).
EYE_SETS = ((33, 133, 159, 145, 160, 144, 158, 153), (362, 263, 386, 374, 385, 380, 387, 373))

DARK_BELOW = 60.0            # mean grey level of the centre of the picture (0-255)
BRIGHT_ABOVE = 225.0
GLARE_GREY = 250             # a pixel this bright inside the eye boxes counts as glare
GLARE_FRAME_PCT = 3.0        # a frame has glare when this % of its eye-box pixels are glare
BLUR_BELOW = 12.0            # variance of the Laplacian (sharpness) of the grey picture
MIN_FRAMES = 10
LIVE_WINDOW = 20             # frames looked at for the live hint

ISSUES = ("no_face", "glare", "dark", "bright", "blurry")


def eye_boxes(get_xy, width, height, pad=0.4):
    """Boxes (x0, y0, x1, y1) around both eyes. get_xy(i) -> (x, y) pixel position of landmark i."""
    boxes = []
    for ids in EYE_SETS:
        pts = np.array([get_xy(i) for i in ids], dtype=float)
        x0, y0 = pts.min(axis=0)
        x1, y1 = pts.max(axis=0)
        bw, bh = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
        x0, x1 = x0 - pad * bw, x1 + pad * bw
        y0, y1 = y0 - pad * bh * 1.5, y1 + pad * bh * 1.5
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        x1, y1 = min(width, int(x1)), min(height, int(y1))
        if x1 - x0 >= 4 and y1 - y0 >= 4:
            boxes.append((x0, y0, x1, y1))
    return boxes


def getter_from_landmarks(landmarks, width, height):
    """Accepts a MediaPipe landmark list (normalised .x/.y), an (N, 2) pixel array, or None."""
    if landmarks is None:
        return None
    if hasattr(landmarks, "landmark"):
        lm = landmarks.landmark
        return lambda i: (lm[i].x * width, lm[i].y * height)
    arr = np.asarray(landmarks)
    if arr.ndim == 2 and arr.shape[0] > max(max(s) for s in EYE_SETS):
        return lambda i: (float(arr[i][0]), float(arr[i][1]))
    return None


def frame_stats(frame_bgr, get_xy=None):
    """Measure one frame. get_xy (optional) lets the glare check look only at the eye regions."""
    h, w = frame_bgr.shape[:2]
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    centre = gray[int(h * 0.2):int(h * 0.8), int(w * 0.2):int(w * 0.8)]
    brightness = float(centre.mean()) if centre.size else float(gray.mean())
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    over_pct = float((gray >= GLARE_GREY).mean() * 100.0)
    glare_pct = None
    if get_xy is not None:
        try:
            boxes = eye_boxes(get_xy, w, h)
        except Exception:
            boxes = []
        if boxes:
            total = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in boxes)
            hot = sum(int((gray[y0:y1, x0:x1] >= GLARE_GREY).sum()) for x0, y0, x1, y1 in boxes)
            glare_pct = hot / total * 100.0
    return {
        "brightness": round(brightness, 1),
        "sharpness": round(sharpness, 1),
        "over_pct": round(over_pct, 2),
        "glare_pct": None if glare_pct is None else round(glare_pct, 2),
        "dark": brightness < DARK_BELOW,
        "bright": brightness > BRIGHT_ABOVE,
        "glare": glare_pct is not None and glare_pct >= GLARE_FRAME_PCT,
        "blurry": sharpness < BLUR_BELOW,
    }


def frame_issues(stats, face_found):
    out = []
    if not face_found:
        out.append("no_face")
    for key in ("glare", "dark", "bright", "blurry"):
        if stats.get(key):
            out.append(key)
    return out


class QualityTracker:
    """Collects per-frame measurements for one test run."""

    def __init__(self, clock):
        self.clock = clock
        self.frames = 0
        self.face_frames = 0
        self.counts = {k: 0 for k in ("glare", "dark", "bright", "blurry")}
        self.glare_checked = 0
        self.first_t = None
        self.last_t = None
        self.recent = deque(maxlen=LIVE_WINDOW)

    def add(self, stats, face_found, now=None):
        now = self.clock() if now is None else now
        self.frames += 1
        if self.first_t is None:
            self.first_t = now
        self.last_t = now
        if face_found:
            self.face_frames += 1
        if stats.get("glare_pct") is not None:
            self.glare_checked += 1
        for key in self.counts:
            if stats.get(key):
                self.counts[key] += 1
        self.recent.append(frame_issues(stats, face_found))

    def fps(self):
        if self.frames < 2 or self.last_t is None or self.last_t <= self.first_t:
            return 0.0
        return (self.frames - 1) / (self.last_t - self.first_t)

    def live(self):
        """The one issue present in at least half of the latest frames (or None)."""
        if len(self.recent) < 6:
            return {"issue": None}
        for issue in ISSUES:
            n = sum(1 for r in self.recent if issue in r)
            if n >= len(self.recent) / 2:
                return {"issue": issue}
        return {"issue": None}

    def summary(self):
        n = self.frames
        if n == 0:
            return {"grade": "poor", "frames": 0, "fps": 0.0, "issues": ["no_frames"], "face_pct": 0.0,
                    "glare_pct": None, "dark_pct": 0.0, "bright_pct": 0.0, "blurry_pct": 0.0}
        pct = lambda c, d: (c / d * 100.0) if d else 0.0
        face_pct = pct(self.face_frames, n)
        glare_pct = pct(self.counts["glare"], self.glare_checked) if self.glare_checked else None
        dark_pct = pct(self.counts["dark"], n)
        bright_pct = pct(self.counts["bright"], n)
        blur_pct = pct(self.counts["blurry"], n)
        fps = self.fps()
        issues = []
        grade = "good"

        def worse(level):
            nonlocal grade
            order = {"good": 0, "fair": 1, "poor": 2}
            if order[level] > order[grade]:
                grade = level

        if n < MIN_FRAMES:
            worse("poor"); issues.append("too_few_frames")
        if face_pct < 60:
            worse("poor"); issues.append("no_face")
        elif face_pct < 85:
            worse("fair"); issues.append("no_face")
        if glare_pct is not None:
            if glare_pct >= 40:
                worse("poor"); issues.append("glare")
            elif glare_pct >= 15:
                worse("fair"); issues.append("glare")
        for name, val in (("dark", dark_pct), ("bright", bright_pct)):
            if val >= 50:
                worse("poor"); issues.append(name)
            elif val >= 20:
                worse("fair"); issues.append(name)
        if blur_pct >= 50:
            worse("fair"); issues.append("blurry")
        if n >= MIN_FRAMES:
            if fps < 5:
                worse("poor"); issues.append("low_fps")
            elif fps < 10:
                worse("fair"); issues.append("low_fps")
        return {
            "grade": grade, "frames": n, "fps": round(fps, 1), "issues": issues,
            "face_pct": round(face_pct, 1),
            "glare_pct": None if glare_pct is None else round(glare_pct, 1),
            "dark_pct": round(dark_pct, 1), "bright_pct": round(bright_pct, 1), "blurry_pct": round(blur_pct, 1),
        }
