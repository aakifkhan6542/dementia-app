from flask import g, request

from backend.controllers import services
from backend.errors import conflict
from backend.middleware.validators import read_body
from backend.services.gaze_service import GazeRun
from backend.services.image_utils import decode_frame


def start():
    svc = services()
    session = g.session
    with session.lock:
        if session.gaze is not None:
            session.gaze.close()
        face_mesh = svc.face_mesh_factory()            # may raise 503 if MediaPipe is unusable
        session.gaze = GazeRun(face_mesh, total_trials=svc.config.GAZE_TOTAL_TRIALS, clock=svc.clock, rng=svc.rng,
                               improved=svc.config.EYE_ALGORITHM != "crat")
        session.gaze.start()
        state = session.gaze.snapshot()
    return {"state": state,
            "instructions": "Keep your head still. Look left, centre and right when asked, then follow the dot."}


def _require_run(session):
    if session.gaze is None:
        raise conflict("The gaze test has not been started.", "gaze_not_started")
    return session.gaze


def frame():
    svc = services()
    data = read_body(svc.config.MAX_FRAME_BYTES, "frame")
    session = g.session
    run = _require_run(session)
    img = decode_frame(data)
    with session.lock:
        state = run.process(img, capture_ms=request.headers.get("X-Capture-Ms"))
        body = {"state": state}
        if state["done"] and not run.finished:
            run.finish()
        if run.finished:
            body["result"] = run.result
    return body


def stop():
    session = g.session
    run = _require_run(session)
    with session.lock:
        result = run.finish()
        return {"state": run.snapshot(), "result": result}


def get():
    run = g.session.gaze
    if run is None:
        return {"status": "not_started"}
    with g.session.lock:
        return {"status": "done" if run.finished else "running" if run.active else "stopped",
                "state": run.snapshot(), "result": run.result}
