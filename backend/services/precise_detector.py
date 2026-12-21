"""Eye detector that keeps landmark positions as decimals.

core/mediapipe_detector.py turns every landmark into a whole pixel (int(x * w)) before it
computes the eye aspect ratio. In a 640 px picture an eye is only about 10 to 15 px tall, so a
rounding error of half a pixel moves the EAR by several hundredths, which is as big as the
difference between an open eye and a half-closed one. This subclass uses the same landmarks
and the same EAR formula but does not round. Everything else is inherited unchanged.
"""
import cv2

from mediapipe_detector import MediaPipeEyeDetector
from backend.services.signal_proc import eye_aspect_ratio


class PreciseEyeDetector(MediaPipeEyeDetector):
    def _ear(self, landmarks, indices, w, h):
        pts = {i: (landmarks.landmark[i].x * w, landmarks.landmark[i].y * h) for i in indices}
        order = list(indices)
        return eye_aspect_ratio(pts, order) or 0.0

    def process_frame(self, frame):
        results = self.face_mesh.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        if not results.multi_face_landmarks:
            return {"face_detected": False}
        h, w = frame.shape[:2]
        lm = results.multi_face_landmarks[0]
        return {"face_detected": True,
                "left_ear": self._ear(lm, self.left_eye_indices, w, h),
                "right_ear": self._ear(lm, self.right_eye_indices, w, h),
                "face_landmarks": lm}
