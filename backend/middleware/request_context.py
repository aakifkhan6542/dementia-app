"""Request id + access log. Every response carries X-Request-ID and X-Response-Time-ms."""
import logging
import time
import uuid

from flask import g, request

log = logging.getLogger("crat.access")


def init_request_context(app):
    @app.before_request
    def _start():
        g.request_id = (request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16])[:64]
        g.started = time.perf_counter()

    @app.after_request
    def _finish(response):
        ms = (time.perf_counter() - getattr(g, "started", time.perf_counter())) * 1000.0
        response.headers["X-Request-ID"] = getattr(g, "request_id", "-")
        response.headers["X-Response-Time-ms"] = f"{ms:.1f}"
        # Camera frames arrive ~15x/second; keep the log readable.
        if not request.path.endswith("/frame"):
            log.info("%s %s -> %s (%.1f ms) [%s]", request.method, request.path,
                     response.status_code, ms, getattr(g, "request_id", "-"))
        return response
