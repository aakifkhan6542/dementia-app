"""API error type. Controllers raise it; the error-handler middleware turns it into JSON."""


class ApiError(Exception):
    def __init__(self, status, code, message, details=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details

    def to_dict(self):
        body = {"code": self.code, "message": self.message}
        if self.details is not None:
            body["details"] = self.details
        return {"error": body}


def bad_request(message, code="bad_request", details=None):
    return ApiError(400, code, message, details)


def not_found(message, code="not_found"):
    return ApiError(404, code, message)


def conflict(message, code="conflict"):
    return ApiError(409, code, message)


def unavailable(message, code="unavailable"):
    return ApiError(503, code, message)
