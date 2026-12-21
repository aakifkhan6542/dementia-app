"""Turns every error into the same JSON shape: {"error": {"code", "message"}}."""
import logging

from flask import jsonify, request
from werkzeug.exceptions import HTTPException

from backend.errors import ApiError

log = logging.getLogger("crat.errors")


def _json_error(status, code, message, details=None):
    body = {"error": {"code": code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return jsonify(body), status


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def _api_error(err):
        return jsonify(err.to_dict()), err.status

    @app.errorhandler(HTTPException)
    def _http_error(err):
        if not request.path.startswith("/api/"):
            return err
        codes = {400: "bad_request", 404: "not_found", 405: "method_not_allowed", 413: "payload_too_large",
                 415: "unsupported_media_type"}
        message = {413: "The upload is too large."}.get(err.code, err.description)
        return _json_error(err.code, codes.get(err.code, "http_error"), message)

    @app.errorhandler(Exception)
    def _unhandled(err):
        log.exception("Unhandled error on %s %s", request.method, request.path)
        if not request.path.startswith("/api/"):
            raise err
        return _json_error(500, "internal_error", "Something went wrong on the server.")
