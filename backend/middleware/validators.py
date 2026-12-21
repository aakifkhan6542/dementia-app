"""Request-body helpers used by controllers."""
from flask import request

from backend.errors import ApiError, bad_request


def read_body(max_bytes, what="body"):
    """Raw request body with a size check (frames and audio are sent as raw bytes)."""
    length = request.content_length
    if length is not None and length > max_bytes:
        raise ApiError(413, "payload_too_large", f"The {what} is larger than {max_bytes // 1024} KB.")
    data = request.get_data(cache=False)
    if len(data) > max_bytes:
        raise ApiError(413, "payload_too_large", f"The {what} is larger than {max_bytes // 1024} KB.")
    return data


def read_json(required=False):
    if not request.data and not required:
        return {}
    data = request.get_json(silent=True)
    if data is None:
        if required:
            raise bad_request("A JSON body is required.", "invalid_json")
        return {}
    if not isinstance(data, dict):
        raise bad_request("The JSON body must be an object.", "invalid_json")
    return data


def clean_text(value, max_len, field):
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request(f"'{field}' must be text.", "invalid_field")
    value = value.strip()
    if len(value) > max_len:
        raise bad_request(f"'{field}' is longer than {max_len} characters.", "invalid_field")
    return value or None


def clean_patient(payload):
    """Optional profile for the report header. Only these fields are kept."""
    p = payload.get("patient") if isinstance(payload.get("patient"), dict) else {}
    out = {}
    name = clean_text(p.get("name"), 80, "name")
    if name:
        out["name"] = name
    age = p.get("age")
    if age is not None:
        try:
            age = int(age)
        except (TypeError, ValueError):
            raise bad_request("'age' must be a number.", "invalid_field")
        if not 18 <= age <= 120:
            raise bad_request("'age' must be between 18 and 120.", "invalid_field")
        out["age"] = age
    if p.get("glasses") is not None:
        out["glasses"] = bool(p.get("glasses"))
    if p.get("language") is not None:
        if p.get("language") not in ("en", "ml"):
            raise bad_request("'language' must be 'en' or 'ml'.", "invalid_field")
        out["language"] = p["language"]
    if p.get("consent") is not None:
        out["consent"] = bool(p.get("consent"))
    for key in ("gender",):
        v = clean_text(p.get(key), 40, key)
        if v:
            out[key] = v
    return out
