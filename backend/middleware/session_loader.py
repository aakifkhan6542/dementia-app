"""Loads the session named in the URL into flask.g before the controller runs."""
from flask import current_app, g

from backend.errors import not_found


def load_session(session_id):
    services = current_app.extensions["crat"]
    session = services.sessions.get(session_id)
    if session is None:
        raise not_found("Session not found or expired. Start a new session.", "session_not_found")
    g.session = session
    return session
