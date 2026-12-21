"""All HTTP routes live under /api. One blueprint, one module per resource."""
from flask import Blueprint

from backend.middleware.session_loader import load_session
from backend.routes import blink, gaze, health, quality, results, sessions, speech, trends, voice

api = Blueprint("api", __name__, url_prefix="/api")


@api.url_value_preprocessor
def _load_session_for_session_routes(endpoint, values):
    """Any route with <session_id> in its URL gets g.session loaded (404 if it is unknown)."""
    if values and "session_id" in values:
        load_session(values.pop("session_id"))


for module in (health, sessions, blink, gaze, voice, speech, quality, results, trends):
    module.register(api)
