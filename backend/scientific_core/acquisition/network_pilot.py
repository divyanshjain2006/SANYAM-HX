"""Exercise the production-capable transport with synthetic local TLS only."""

import re
import time
from contextlib import ExitStack
from pathlib import Path
from threading import Event

from .https_transport import LoopbackEndpoint, authorize_production, _loopback_exchange
from .journal import open_journal
from .manifest import CoverageNotice, Receipt
from .runner import _run_authorized, _start_attempt
from .scope import PILOT, Execution, Request, Scope, authorize
from .storage import SyntheticAssetStore
from .transport import AdmittedBody, SyntheticCredential

_BATCH_SECONDS = PILOT.deadline_seconds * PILOT.max_requests


def run_production_pilot() -> None:
    """Fail closed until a separate live execution grant is implemented and accepted."""
    authorize_production()


def run_loopback_pilot(
    endpoint: LoopbackEndpoint,
    credential: SyntheticCredential,
    *,
    asset_dir: Path,
    journal_dir: Path,
    cancel: Event | None = None,
    scope: Scope = PILOT,
    notices: tuple[CoverageNotice, ...] = (),
    source_revision: str | None = None,
    request_seconds: float = PILOT.deadline_seconds,
    batch_seconds: float = _BATCH_SECONDS,
) -> dict:
    """Run the fixed pilot against a synthetic local TLS fixture in a new journal."""
    scope = authorize(scope, Execution.SYNTHETIC)
    if type(endpoint) is not LoopbackEndpoint or type(credential) is not SyntheticCredential:
        raise PermissionError("Explicit synthetic loopback evidence is required.")
    if not 0 < request_seconds <= PILOT.deadline_seconds or not 0 < batch_seconds <= _BATCH_SECONDS:
        raise ValueError("Loopback time limits must fit the approved pilot budgets.")
    if source_revision is not None and not re.fullmatch(r"[a-f0-9]{40}", source_revision):
        raise ValueError("Source revision must be a full lowercase Git SHA.")
    if not all(type(notice) is CoverageNotice for notice in notices):
        raise ValueError("Only typed synthetic coverage notices are supported.")
    if asset_dir.resolve() == journal_dir.resolve():
        raise ValueError("Raw assets and the request journal require separate directories.")
    store = SyntheticAssetStore(asset_dir)
    store.validate()
    cancelled = cancel if cancel is not None else Event()
    batch_deadline = time.monotonic() + batch_seconds

    def stop() -> str | None:
        if cancelled.is_set():
            return "BATCH_STOPPED_CANCELLED"
        if time.monotonic() >= batch_deadline:
            return "BATCH_STOPPED_DEADLINE"
        return None

    with open_journal(journal_dir) as journal:

        def attempt(request: Request, cap: int) -> tuple[Receipt, AdmittedBody | None]:
            journal.dispatch(request)
            deadline = min(time.monotonic() + request_seconds, batch_deadline)
            with ExitStack() as stack:
                receipt, body = _start_attempt(
                    request,
                    lambda deadline: stack.enter_context(
                        _loopback_exchange(endpoint, request, credential, deadline, cancelled)
                    ),
                    credential,
                    time.monotonic,
                    request_seconds,
                    cap,
                    deadline,
                )
            if body is not None and (cancelled.is_set() or time.monotonic() >= deadline):
                receipt.reason = "CANCELLED" if cancelled.is_set() else "TRANSPORT_FAILURE"
                assert receipt.response is not None
                if not cancelled.is_set():
                    receipt.response.diagnostic = "DEADLINE_EXCEEDED"
                receipt.response.rejected_bytes = receipt.response.received_bytes
                body = None
            return receipt, body

        manifest = _run_authorized(
            attempt,
            store,
            scope=scope,
            notices=notices,
            source_revision=source_revision,
            stop_requested=stop,
            record=journal.record,
            run_id=journal.run_id,
            require_media_type=True,
        )
        manifest["versions"]["mechanism"] = "DATA-02"
        journal.finalize(manifest)
        return manifest
