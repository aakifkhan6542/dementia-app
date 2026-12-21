"""MediaPipe Face Mesh wrapper used by the gaze test.

gui_app.py creates ``mp.solutions.face_mesh.FaceMesh(refine_landmarks=True)`` for the
gaze experiment (refine_landmarks is required for the iris landmarks 469-477).
This keeps exactly that call. The blink test uses core/mediapipe_detector.py as-is.
"""
import cv2
import numpy as np

from backend.errors import unavailable

IRIS_LANDMARK_COUNT = 478   # 468 mesh points + 10 iris points


def require_solutions_api():
    """Import mediapipe and make sure the legacy ``solutions`` API exists (see SETUP.md)."""
    try:
        import mediapipe as mp
    except Exception as exc:                                   # pragma: no cover - env specific
        raise unavailable(f"MediaPipe could not be imported: {exc}", "mediapipe_missing")
    if not hasattr(mp, "solutions"):
        raise unavailable(
            "This MediaPipe build has no 'solutions' API. Use Python 3.12 with "
            "mediapipe==0.10.21 (see SETUP.md / requirements.txt).", "mediapipe_incompatible")
    return mp


class FaceMeshService:
    def __init__(self):
        mp = require_solutions_api()
        self._face_mesh = mp.solutions.face_mesh.FaceMesh(refine_landmarks=True)

    def mesh_points(self, frame_bgr):
        """Return an (N, 2) float array of landmark pixel coordinates, or None if no face is seen.

        Same landmarks as gui_app.gaze_capture_loop, but kept as decimals: whole-pixel rounding
        is a large share of the iris movement inside a 60 px wide eye.
        """
        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        results = self._face_mesh.process(rgb)
        if not results.multi_face_landmarks:
            return None
        pts = np.array([(p.x * w, p.y * h) for p in results.multi_face_landmarks[0].landmark], dtype=float)
        if pts.shape[0] < IRIS_LANDMARK_COUNT:
            return None
        return pts

    def close(self):
        try:
            self._face_mesh.close()
        except Exception:
            pass
