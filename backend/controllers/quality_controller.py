from flask import g

from backend.controllers import services
from backend.middleware.validators import read_body
from backend.services.image_utils import decode_frame
from backend.services.quality import frame_issues, frame_stats, getter_from_landmarks


def check():
    """Set-up picture check: one frame in, what is wrong with the picture out."""
    svc = services()
    data = read_body(svc.config.MAX_FRAME_BYTES, "frame")
    img = decode_frame(data)
    session = g.session
    with session.lock:
        if session.preflight is None:
            session.preflight = svc.face_mesh_factory()       # may raise 503 if MediaPipe is unusable
        pts = session.preflight.mesh_points(img)
    h, w = img.shape[:2]
    stats = frame_stats(img, getter_from_landmarks(pts, w, h))
    face = pts is not None
    issues = frame_issues(stats, face)
    return {"face_found": face, "ok": not issues, "issues": issues, "stats": stats}
