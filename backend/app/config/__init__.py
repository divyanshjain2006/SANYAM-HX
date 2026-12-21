"""Local synthetic deployment settings."""

from dataclasses import dataclass

DEVELOPMENT_HOST = "127.0.0.1"


@dataclass(frozen=True, slots=True)
class Settings:
    """Bounds for the local HTTP adapter and its immutable fixture catalog."""

    allowed_origins: tuple[str, ...] = (
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:4173",
        "http://localhost:4173",
    )
    cursor_ttl_seconds: int = 900
    configuration_resolution: bool = False
    run_discovery: bool = False


MAX_JSON_BYTES = 64 * 1024
MAX_TARGET_BYTES = 8 * 1024
MAX_TIME_WINDOW_DAYS = 366
WIRE_TARGET_LENGTH = "sanyam.wire_target_length"
TRUSTED_LOCAL_SYNTHETIC = "sanyam.trusted_local_synthetic"
