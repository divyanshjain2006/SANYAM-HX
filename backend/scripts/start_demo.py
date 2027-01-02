"""Install and launch the local synthetic demos from this checkout."""

import argparse
import os
import platform
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VENV = ROOT / ".venv"
PYTHON = VENV / "bin" / "python"
FRONTEND = ROOT / "frontend"
VITE = FRONTEND / "node_modules" / "vite" / "bin" / "vite.js"
HOST = "127.0.0.1"
FRONTEND_PORT = 4173
API_PORT = 8000
FRONTEND_URL = f"http://{HOST}:{FRONTEND_PORT}"
API_URL = f"http://{HOST}:{API_PORT}"
SCRIPT = "python3.12 backend/scripts/start_demo.py"


class DemoError(Exception):
    """A startup problem with a recovery instruction."""


def require_tool(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise DemoError(f"Install Node.js 24 with npm and put {name} on PATH.")
    return path


def node_path() -> str:
    node = require_tool("node")
    version = subprocess.check_output([node, "--version"], text=True).strip()
    if not version.startswith("v24."):
        raise DemoError(f"Node.js 24 is required. Found {version}. Select Node.js 24 and retry.")
    return node


def run_checked(command, problem: str, *, cwd: Path = ROOT, env: dict | None = None) -> None:
    try:
        subprocess.run(command, cwd=cwd, check=True, env=env)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise DemoError(problem) from exc


def scientific_core_check() -> None:
    run_checked(
        [PYTHON, "-I", "-B", "backend/scripts/install_scientific_core.py", "--check"],
        f"Scientific-core registration or dependencies failed. Run '{SCRIPT} install computed'.",
    )


def require_computed_platform() -> None:
    if sys.implementation.name != "cpython" or platform.machine() not in {"x86_64", "AMD64"}:
        raise DemoError(
            "The computed lock needs x86-64 CPython 3.12. "
            "Use an Intel macOS or Linux x86-64 interpreter, or choose offline mode."
        )


def install(mode: str) -> None:
    npm = require_tool("npm")
    if mode == "computed":
        require_computed_platform()
        if VENV.is_symlink() or (VENV.exists() and not (VENV / "pyvenv.cfg").is_file()):
            raise DemoError("Use a checkout-owned .venv. Move the existing path aside and retry.")
        if not VENV.exists():
            run_checked(
                [sys.executable, "-m", "venv", VENV],
                "Could not create .venv. Check permissions and install Python 3.12 venv support.",
            )
        run_checked(
            [
                PYTHON,
                "-I",
                "-c",
                "import pathlib, sys; "
                "assert sys.version_info[:2] == (3, 12) and sys.prefix != sys.base_prefix "
                "and pathlib.Path(sys.prefix).resolve() == pathlib.Path('.venv').resolve()",
            ],
            "The .venv interpreter must be this checkout's Python 3.12. Move .venv aside and retry.",
        )
        run_checked(
            [
                PYTHON,
                "-m",
                "pip",
                "--isolated",
                "install",
                "--disable-pip-version-check",
                "--only-binary=:all:",
                "--require-hashes",
                "-r",
                "backend/requirements/application.lock",
            ],
            "Python lock installation failed. Check approved package access and the supported wheel platform.",
        )
        run_checked(
            [PYTHON, "-B", "backend/scripts/install_scientific_core.py"],
            "Could not register the scientific core. Check .venv ownership and permissions.",
        )
        scientific_core_check()
        run_checked(
            [PYTHON, "-m", "pip", "--disable-pip-version-check", "check"],
            "Python packages are inconsistent. Move .venv aside and retry the computed installation.",
        )
    run_checked(
        [npm, "--prefix", FRONTEND, "ci", "--ignore-scripts", "--no-audit", "--no-fund"],
        "Frontend installation failed. Check npm registry access, Node.js 24 and the package lock.",
    )
    print(f"Dependencies ready. Start with '{SCRIPT} run {mode}'.")


def require_free_port(port: int, name: str) -> None:
    try:
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((HOST, port))
    except OSError as exc:
        raise DemoError(
            f"{name} cannot bind {HOST}:{port} ({exc.strerror}). "
            "Stop the other local demo or release that port and retry."
        ) from exc


def check_processes(processes: dict[str, subprocess.Popen]) -> None:
    for name, process in processes.items():
        status = process.poll()
        if status is not None:
            raise DemoError(f"{name} exited with status {status}. See its output above and retry.")


def wait_for_http(processes: dict, name: str, port: int, path: str) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        check_processes(processes)
        connection = HTTPConnection(HOST, port, timeout=0.5)
        try:
            connection.request("GET", path)
            if connection.getresponse().status == 200:
                check_processes(processes)
                return
        except (OSError, HTTPException):
            pass
        finally:
            connection.close()
        time.sleep(0.1)
    raise DemoError(f"{name} did not become ready on {HOST}:{port}. Check its output above.")


def stop_processes(processes: dict[str, subprocess.Popen]) -> None:
    for process in processes.values():
        if process.poll() is None:
            process.terminate()
    for process in processes.values():
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def serve(mode: str, node: str, build_dir: Path, database: Path | None, env: dict) -> None:
    processes = {}
    try:
        if database is not None:
            print(f"Starting computed backend on port {API_PORT}...", flush=True)
            command = [PYTHON, "-B", "-m", "backend.scripts.demo_alg01", "--database", database]
            processes["Backend"] = subprocess.Popen(
                [*command, "serve"], cwd=ROOT, start_new_session=True
            )
            wait_for_http(processes, "Backend", API_PORT, "/health")
            print(f"Backend ready. Use {API_URL} in Studio Settings.", flush=True)
        else:
            print("Backend skipped. Use Synthetic fixtures · Offline in Settings.", flush=True)

        print(f"Starting frontend on port {FRONTEND_PORT}...", flush=True)
        processes["Frontend"] = subprocess.Popen(
            [
                node,
                VITE,
                "preview",
                "--outDir",
                build_dir,
                "--host",
                HOST,
                "--port",
                str(FRONTEND_PORT),
                "--strictPort",
            ],
            cwd=FRONTEND,
            env=env,
            start_new_session=True,
        )
        wait_for_http(processes, "Frontend", FRONTEND_PORT, "/studio")
        print(f"Frontend ready ({mode}). Open {FRONTEND_URL}/studio", flush=True)
        if database is not None:
            command_text = (
                f".venv/bin/python -B -m backend.scripts.demo_alg01 "
                f"--database {shlex.quote(str(database))}"
            )
            print(
                "In a second terminal at the repository root, replace the placeholder with the receipt ID:"
            )
            print("RUN_ID='paste-run-id-from-the-HTTP-202-receipt'")
            print(f'{command_text} execute "$RUN_ID"')
            print(f'{command_text} inspect "$RUN_ID"')
        print("Press Ctrl+C in this terminal to stop the demo.", flush=True)
        while True:
            check_processes(processes)
            time.sleep(0.25)
    finally:
        stop_processes(processes)
        if processes:
            print("Demo services stopped.", flush=True)


def start(mode: str, node: str) -> None:
    computed = mode == "computed"
    if not VITE.is_file():
        raise DemoError(f"Frontend dependencies are missing. Run '{SCRIPT} install {mode}'.")
    if computed:
        require_computed_platform()
        scientific_core_check()
    require_free_port(FRONTEND_PORT, "Frontend")
    if computed:
        require_free_port(API_PORT, "Backend")

    with tempfile.TemporaryDirectory(prefix="sanyam-demo-ui-") as build:
        env = {
            **os.environ,
            "VITE_API_BASE_URL": API_URL if computed else "",
            "VITE_ADDITIONAL_SERVER_ALLOWED_HOSTS": "",
            "VITE_CACHE_DIR": str(Path(build) / "cache"),
        }
        output = Path(build) / "dist"
        print("Building the local frontend...", flush=True)
        run_checked(
            [node, VITE, "build", "--outDir", output],
            f"Frontend build failed. See the output and rerun '{SCRIPT} install {mode}'.",
            cwd=FRONTEND,
            env=env,
        )
        database = None
        if computed:
            database = Path(tempfile.mkdtemp(prefix="sanyam-alg01-")) / "research.sqlite3"
            print(f"Private demo database will be kept at {database}", flush=True)
            run_checked(
                [PYTHON, "-B", "-m", "backend.scripts.demo_alg01", "--database", database, "init"],
                "Could not initialize the synthetic database. Check temporary storage permissions and space.",
            )
        serve(mode, node, output, database, env)


def stop_on_term(_signum, _frame) -> None:
    raise KeyboardInterrupt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "run"))
    parser.add_argument("mode", choices=("offline", "computed"), nargs="?", default="offline")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, stop_on_term)
    try:
        if sys.version_info[:2] != (3, 12) or sys.platform not in {"darwin", "linux"}:
            raise DemoError("Run this command with Python 3.12 on macOS or Linux.")
        node = node_path()
        if args.action == "install":
            install(args.mode)
        else:
            start(args.mode, node)
    except KeyboardInterrupt:
        return 130
    except (DemoError, OSError, subprocess.CalledProcessError) as exc:
        print(f"Demo error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
