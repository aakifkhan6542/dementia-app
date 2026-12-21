from flask import g, request

from backend.controllers import services
from backend.errors import bad_request
from backend.middleware.validators import read_body


def _lang(default="en"):
    lang = request.args.get("lang") or default
    if lang not in ("en", "ml"):
        raise bad_request("'lang' must be 'en' or 'ml'.", "invalid_field")
    return lang


def tasks():
    lang = _lang()
    return {"language": lang, "tasks": services().speech.public_tasks(lang)}


def submit(task_id):
    svc = services()
    lang = _lang(g.session.patient.get("language", "en"))
    data = read_body(svc.config.MAX_AUDIO_BYTES, "recording")
    if not data:
        raise bad_request("Send the WAV recording as the request body.", "empty_audio")
    svc.speech.submit(g.session, task_id, data, lang)
    return {"status": "processing"}


def status(task_id):
    return services().speech.status(g.session, task_id)


def status_all():
    return {"tasks": services().speech.status(g.session)}
