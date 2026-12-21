from enum import StrEnum


class ErrorCode(StrEnum):
    UNAUTHORIZED = "UNAUTHORIZED"  # 401
    NOT_FOUND = "NOT_FOUND"  # 404
    CONFLICT = "CONFLICT"  # 409
    VALIDATION_ERROR = "VALIDATION_ERROR"  # 422 or 400
    FORBIDDEN = "FORBIDDEN" # 403
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"  # 500
    HTTP_ERROR = "HTTP_ERROR"  # 4xx / 5xx (Generic fallback for HTTP exceptions)
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"  # 405


class AuthProvider(StrEnum):
    google = "google"
    github = "github"
