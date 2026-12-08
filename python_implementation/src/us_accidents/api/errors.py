class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: list | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


def unavailable(message: str) -> ApiError:
    return ApiError(503, "service_unavailable", message)


def invalid_input(details: list) -> ApiError:
    return ApiError(422, "invalid_input", "The request contains invalid values.", details)
