"""Single-instance background worker for GateFlow simulated demo telemetry."""
import asyncio
import logging
import os
from app.config import get_settings
from app.database import SessionLocal
from app.security import LOCAL_DEV_ENVIRONMENTS
from app.services import gateflow_service

logger = logging.getLogger(__name__)

_worker_lock = asyncio.Lock()
_worker_task: asyncio.Task | None = None
_stop_event: asyncio.Event | None = None


def is_worker_running() -> bool:
    return _worker_task is not None and not _worker_task.done()


def _should_start_worker() -> bool:
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    settings = get_settings()
    return (
        settings.environment.lower() in LOCAL_DEV_ENVIRONMENTS
        and settings.enable_demo_mutations
        and settings.enable_background_telemetry_sim
        and settings.gateflow_sim_interval_seconds > 0
    )


def _execute_tick_sync() -> int:
    with SessionLocal() as db:
        return gateflow_service.run_simulated_telemetry_tick(db)


async def _telemetry_loop(stop_event: asyncio.Event, interval_seconds: int) -> None:
    try:
        updated = await asyncio.to_thread(_execute_tick_sync)
        logger.info("GateFlow initial demo telemetry tick updated %s gates.", updated)
    except Exception as exc:
        logger.warning("GateFlow initial demo telemetry tick skipped: %s", exc)

    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=float(interval_seconds))
            break
        except asyncio.TimeoutError:
            pass

        if stop_event.is_set():
            break

        try:
            updated = await asyncio.to_thread(_execute_tick_sync)
            logger.debug("GateFlow periodic demo telemetry tick updated %s gates.", updated)
        except Exception as exc:
            logger.warning("GateFlow periodic demo telemetry tick failed: %s", exc)


async def start_telemetry_worker() -> bool:
    """Start the background telemetry simulator if enabled and not already active."""
    global _worker_task, _stop_event
    async with _worker_lock:
        if is_worker_running():
            return False
        if not _should_start_worker():
            return False

        settings = get_settings()
        _stop_event = asyncio.Event()
        _worker_task = asyncio.create_task(
            _telemetry_loop(_stop_event, settings.gateflow_sim_interval_seconds),
            name="gateflow-demo-telemetry-worker",
        )
        return True


async def stop_telemetry_worker() -> None:
    """Gracefully signal and await shutdown of the background telemetry simulator."""
    global _worker_task, _stop_event
    async with _worker_lock:
        task = _worker_task
        stop_ev = _stop_event
        _worker_task = None
        _stop_event = None

    if stop_ev is not None:
        stop_ev.set()
    if task is not None and not task.done():
        try:
            await asyncio.wait_for(task, timeout=5.0)
        except asyncio.TimeoutError:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        except asyncio.CancelledError:
            pass
