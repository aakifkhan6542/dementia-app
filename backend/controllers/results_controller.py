from flask import g

from backend.controllers import services
from backend.services.scoring_service import build_results


def get():
    session = g.session
    with session.lock:
        body = build_results(session, services().config.CORE_DIR, quality_gate=services().config.QUALITY_GATE)
    body["patient"] = session.patient
    return body
