"""Safe application errors mapped to OpenAPI Problems at the HTTP boundary."""


def issue(code: str, message: str, field: str | None = None) -> dict[str, str]:
    result = {"code": code, "message": message}
    if field:
        result["field"] = field
    return result


class ProblemError(Exception):
    def __init__(self, code: str, message: str, *, issues: tuple[dict[str, str], ...] = ()) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.issues = issues


def not_found() -> ProblemError:
    """Use the same message for unknown and out-of-scope resources."""
    return ProblemError("NOT_FOUND", "The requested resource is unavailable.")
