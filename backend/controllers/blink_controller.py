from flask import g, request

from backend.controllers import services
from backend.errors import bad_request, conflict
from backend.middleware.validators import read_body
from backend.services.blink_service import BlinkRun
from backend.services.image_utils import decode_frame
from backend.services.signal_proc import ImprovedBlinkAnalyzer


def start():
    svc = services()
    session = g.session
    body = request.get_json(silent=True)
    context = (body.get("context") if isinstance(body, dict) else None) or "standalone"
    if context not in ("standalone", "voice"):
        raise bad_request("'context' must be 'standalone' or 'voice'.", "invalid_field")
    with session.lock:
        if session.blink is not None:
            session.blink.close()
        detector = svc.blink_detector_factory()        # may raise 503 if MediaPipe is unusable
        analyzer = ImprovedBlinkAnalyzer(window_size=60) if svc.config.EYE_ALGORITHM != "crat" else None
        if context == "voice":
            run = BlinkRun(detector, total_seconds=svc.config.BLINK_PASSIVE_MAX_SECONDS, clock=svc.clock,
                           warmup_s=svc.config.BLINK_WARMUP_S, context="voice", analyzer=analyzer)
        else:
            run = BlinkRun(detector, total_seconds=svc.config.BLINK_TOTAL_SECONDS, clock=svc.clock, analyzer=analyzer)
        session.blink = run
        run.start()
        state = run.state()
    return {"state": state, "instructions": "Look at the screen. The first seconds are used for calibration."}


def _require_run(session):
    if session.blink is None:
        raise conflict("The blink test has not been started.", "blink_not_started")
    return session.blink


def frame():
    svc = services()
    data = read_body(svc.config.MAX_FRAME_BYTES, "frame")
    session = g.session
    run = _require_run(session)
    img = decode_frame(data)
    with session.lock:
        state = run.process(img, capture_ms=request.headers.get("X-Capture-Ms"))
        body = {"state": state}
        if run.finished:
            body["result"] = run.final
    return body


def stop():
    session = g.session
    run = _require_run(session)
    with session.lock:
        result = run.stop()
        return {"state": run.state(), "result": result}


def get():
    run = g.session.blink
    if run is None:
        return {"status": "not_started"}
    with g.session.lock:
        return {"status": "done" if run.finished else "running" if run.active else "stopped",
                "state": run.state(), "result": run.final}
