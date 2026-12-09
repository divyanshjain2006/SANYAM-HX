"""Safe diagnostic types shared by the core and its adapters."""

from dataclasses import dataclass

PathPart = str | int


@dataclass(frozen=True, slots=True)
class Diagnostic:
    category: str
    code: str
    message: str
    path: tuple[PathPart, ...] = ()

    @property
    def pointer(self) -> str:
        return "".join("/" + str(part).replace("~", "~0").replace("/", "~1") for part in self.path)

    def to_dict(self) -> dict[str, str]:
        return {
            "category": self.category,
            "code": self.code,
            "message": self.message,
            "pointer": self.pointer,
        }


class ScientificError(ValueError):
    def __init__(self, diagnostic: Diagnostic) -> None:
        self.diagnostic = diagnostic
        super().__init__(diagnostic.message)


def require(condition: object, code: str, message: str, *path: PathPart) -> None:
    """Raise a semantic diagnostic without interpolating source values."""
    if not condition:
        raise ScientificError(Diagnostic("semantic", code, message, path))
