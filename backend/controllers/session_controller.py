from flask import g

from backend.controllers import services
from backend.errors import unavailable
from backend.middleware.validators import clean_patient, read_json


def _status(run):
    if run is None:
        return "not_started"
    if getattr(run, "finished", False):
        return "done"
    return "running" if run.active else "stopped"


def summary(session):
    voice = session.voice or {}
    return {
        "session_id": session.id,
        "patient": session.patient,
        "created": int(session.created),
        "tests": {
            "blink": _status(session.blink),
            "gaze": _status(session.gaze),
            "voice": voice.get("status", "not_started"),
        },
    }


def create():
    payload = read_json()
    session = services().sessions.create(patient=clean_patient(payload))
    if session is None:
        raise unavailable("The server is at its session limit. Try again in a few minutes.", "too_many_sessions")
    body = summary(session)
    body["expires_after_idle_s"] = services().config.SESSION_TTL_SECONDS
    return body, 201


def get():
    return summary(g.session)


def delete():
    services().sessions.delete(g.session.id)
    return {"deleted": True}
