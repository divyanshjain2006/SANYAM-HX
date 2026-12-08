"""Check the development toolchain without data, credentials, or network calls."""

import platform
import re
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


def tool_version(tool: str, pattern: str) -> str | None:
    """Return a recognized version string from a local command."""
    try:
        result = subprocess.run(
            [tool, "--version"],
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    match = re.fullmatch(pattern, result.stdout.strip())
    return match.group(1) if match else None


def distribution_version(name: str) -> str | None:
    """Return the installed version visible to the running Python."""
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def isolated_repository_venv(root: Path) -> bool:
    """Check that Python is in the repository venv with system packages disabled."""
    expected = root / ".venv"
    if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != expected.resolve():
        return False
    try:
        config = (expected / "pyvenv.cfg").read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return False
    return bool(
        re.search(r"^include-system-site-packages[ \t]*=[ \t]*false[ \t]*$", config, re.I | re.M)
    )


def main() -> int:
    """Report checks and return one if any required check fails."""
    errors = []
    system = platform.system()
    machine = platform.machine()
    print(f"OS: {system} {platform.release()}")
    print(f"CPU architecture: {machine}")
    if system != "Linux" or machine.lower() not in {"x86_64", "amd64"}:
        errors.append("Execution target is Linux x86-64 in GitHub Codespaces.")

    print(f"Python: {platform.python_version()}")
    if sys.version_info[:2] != (3, 12) or sys.version_info.releaselevel != "final":
        errors.append("Python 3.12.x is required.")

    node = tool_version("node", r"v(\d+\.\d+\.\d+)")
    npm = tool_version("npm", r"(\d+\.\d+\.\d+)")
    git = tool_version("git", r"git version (\d+\.\d+(?:\.\d+)?)[^\r\n]*")
    print(f"Node.js: {node or 'unavailable'}")
    print(f"npm: {npm or 'unavailable'}")
    print(f"Git: {git or 'unavailable'}")
    if node is None or not node.startswith("24."):
        errors.append("Node.js 24.x LTS is required.")
    if npm is None:
        errors.append("npm is required.")
    if git is None:
        errors.append("Git is required.")

    root = Path(__file__).resolve().parents[2]
    active_venv = sys.prefix != sys.base_prefix
    isolated = isolated_repository_venv(root)
    venv_status = "inactive"
    if isolated:
        venv_status = "repository .venv (isolated)"
    elif active_venv:
        venv_status = "active (non-compliant)"
    print(f"Virtual environment: {venv_status}")
    if not isolated:
        errors.append("Run the checker with the repository's isolated .venv/bin/python.")

    pip = distribution_version("pip")
    print(f"pip: {pip or 'unavailable'}")
    if pip is None:
        errors.append("pip is required in the project virtual environment.")
    for name in ("pytest", "ruff"):
        installed = distribution_version(name)
        print(f"{name} (optional): {installed or 'not installed'}")

    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if errors:
        return 1
    print("Required runtime checks passed for the configured execution target.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
