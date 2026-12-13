"""Thread-safe bridge allowing synchronous FastAPI/SQLAlchemy services to invoke async infra helpers."""
import asyncio
import logging
from typing import Any, Coroutine, TypeVar

logger = logging.getLogger("arena360.async_bridge")

T = TypeVar("T")

_main_loop: asyncio.AbstractEventLoop | None = None


def set_main_loop(loop: asyncio.AbstractEventLoop | None) -> None:
    global _main_loop
    _main_loop = loop


def get_main_loop() -> asyncio.AbstractEventLoop | None:
    if _main_loop is not None and not _main_loop.is_closed() and _main_loop.is_running():
        return _main_loop
    return None


def clear_main_loop() -> None:
    global _main_loop
    _main_loop = None


def run_coro_sync(coro: Coroutine[Any, Any, T], timeout: float = 3.0) -> tuple[bool, T | None]:
    """Execute a coroutine on the main asyncio loop from a worker thread with a bounded timeout."""
    loop = get_main_loop()
    if loop is None:
        # Close unawaited coroutine cleanly so Python never emits RuntimeWarning.
        coro.close()
        return False, None
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    if current_loop is loop:
        coro.close()
        return False, None

    future = asyncio.run_coroutine_threadsafe(coro, loop)
    try:
        return True, future.result(timeout=timeout)
    except Exception as exc:
        future.cancel()
        logger.debug("Async bridge call did not complete cleanly: %s", type(exc).__name__)
        return False, None


def dispatch_coro_nowait(coro: Coroutine[Any, Any, Any]) -> bool:
    """Schedule a coroutine on the main asyncio loop without blocking the caller thread."""
    loop = get_main_loop()
    if loop is None:
        coro.close()
        return False

    def _schedule() -> None:
        task = loop.create_task(coro)
        task.add_done_callback(_log_task_exception)

    try:
        loop.call_soon_threadsafe(_schedule)
        return True
    except Exception as exc:
        coro.close()
        logger.debug("Failed to schedule async task: %s", type(exc).__name__)
        return False


def _log_task_exception(task: asyncio.Task[Any]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.warning("Background async task error: %s", type(exc).__name__)
