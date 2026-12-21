"""CORS. Uses flask-cors (as the original app.py does) when it is installed, and a
minimal built-in implementation otherwise."""
from flask import request


def init_cors(app):
    origins = app.config.get("CORS_ORIGINS", "*")
    try:
        from flask_cors import CORS
        CORS(app, resources={r"/api/*": {"origins": origins}},
             expose_headers=["X-Request-ID"], supports_credentials=False)
        return
    except ImportError:
        pass

    allowed = [o.strip() for o in str(origins).split(",") if o.strip()]

    @app.after_request
    def _cors(response):
        if not request.path.startswith("/api/"):
            return response
        origin = request.headers.get("Origin")
        if origin and ("*" in allowed or origin in allowed):
            response.headers["Access-Control-Allow-Origin"] = "*" if "*" in allowed else origin
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Request-ID, X-Capture-Ms"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
            response.headers["Access-Control-Expose-Headers"] = "X-Request-ID"
        return response
