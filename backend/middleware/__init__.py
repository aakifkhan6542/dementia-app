from backend.middleware.cors import init_cors
from backend.middleware.error_handlers import register_error_handlers
from backend.middleware.request_context import init_request_context
from backend.middleware.security_headers import init_security_headers


def init_middleware(app):
    """Order matters: request context first (ids/timing), then CORS, headers and errors."""
    init_request_context(app)
    init_cors(app)
    init_security_headers(app)
    register_error_handlers(app)
