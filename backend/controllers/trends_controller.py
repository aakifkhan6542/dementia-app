from flask import request

from backend.errors import bad_request
from backend.services import baseline

_STR = ("name", "language", "blink_context", "certainty", "when")


def _clean(rec, what):
    if not isinstance(rec, dict):
        raise bad_request(f"'{what}' must be an object.", "invalid_field")
    out = {k: (str(rec[k])[:80] if rec.get(k) is not None else None) for k in _STR}
    out["glasses"] = bool(rec.get("glasses"))
    metrics = rec.get("metrics") or {}
    if not isinstance(metrics, dict):
        raise bad_request(f"'{what}.metrics' must be an object.", "invalid_field")
    out["metrics"] = {k: float(v) for k, v in metrics.items()
                      if k in baseline.METRICS and isinstance(v, (int, float)) and not isinstance(v, bool) and v == v
                      and abs(v) < 1e6}
    return out


def compare():
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or "current" not in body:
        raise bad_request("Send JSON with 'current' and 'history'.", "invalid_body")
    hist = body.get("history", [])
    if not isinstance(hist, list):
        raise bad_request("'history' must be a list.", "invalid_field")
    if len(hist) > baseline.MAX_HISTORY:
        raise bad_request(f"At most {baseline.MAX_HISTORY} earlier check-ins.", "too_many")
    return baseline.compare(_clean(body["current"], "current"), [_clean(h, "history item") for h in hist])
