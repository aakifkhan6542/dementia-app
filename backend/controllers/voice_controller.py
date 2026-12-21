from flask import g, request

from backend.controllers import services
from backend.errors import bad_request
from backend.middleware.validators import read_body


def submit():
    svc = services()
    data = read_body(svc.config.MAX_AUDIO_BYTES, "recording")
    if not data:
        raise bad_request("Send the WAV recording as the request body.", "empty_audio")
    lang = request.args.get("lang") or g.session.patient.get("language", "en")
    if lang not in ("en", "ml"):
        raise bad_request("'lang' must be 'en' or 'ml'.", "invalid_field")
    svc.voice.submit(g.session, data, lang)
    return {"status": "processing"}, 202


def status():
    voice = g.session.voice
    if not voice:
        return {"status": "not_started"}
    with g.session.lock:
        body = {"status": voice["status"], "progress": voice.get("progress"),
                "duration_s": voice.get("duration_s")}
        if voice["status"] == "done":
            body["result"] = voice["result"]
        if voice["status"] == "error":
            body["error"] = voice["error"]
        return body
