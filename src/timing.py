"""Lightweight stage timing for roadmap generation diagnostics."""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from functools import wraps
from typing import Any, Callable, Iterator, TypeVar

logger = logging.getLogger("careerpath.timing")

# Ensure logs are visible even if app logging is unset
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        logging.Formatter("[careerpath.timing] %(message)s")
    )
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

F = TypeVar("F", bound=Callable[..., Any])


@dataclass
class StageTiming:
    stage: str
    started_at: float
    finished_at: float | None = None
    duration_s: float | None = None
    success: bool = True
    error: str | None = None
    detail: str = ""


_SESSION: list[StageTiming] = []


def reset_timings() -> None:
    _SESSION.clear()


def get_timings() -> list[dict[str, Any]]:
    return [asdict(t) for t in _SESSION]


def summary_lines() -> list[str]:
    lines = []
    for t in _SESSION:
        status = "OK" if t.success else "FAIL"
        dur = f"{t.duration_s:.3f}s" if t.duration_s is not None else "?"
        extra = f" — {t.detail}" if t.detail else ""
        err = f" | error={t.error}" if t.error else ""
        lines.append(f"{t.stage}: {dur} [{status}]{extra}{err}")
    return lines


@contextmanager
def timed_stage(stage: str, *, detail: str = "") -> Iterator[StageTiming]:
    """Context manager that logs start/end/duration/success for a stage."""
    started = time.perf_counter()
    wall_start = time.strftime("%H:%M:%S")
    logger.info("START %s @ %s%s", stage, wall_start, f" ({detail})" if detail else "")
    record = StageTiming(stage=stage, started_at=started, detail=detail)
    try:
        yield record
        record.success = True
    except Exception as exc:
        # LangGraph interrupt() raises GraphInterrupt as intentional control flow.
        if type(exc).__name__ in {"GraphInterrupt", "NodeInterrupt"}:
            record.success = True
            record.detail = (f"{record.detail} interrupt").strip() if record.detail else "interrupt"
            record.error = None
        else:
            record.success = False
            record.error = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        finished = time.perf_counter()
        record.finished_at = finished
        record.duration_s = finished - started
        wall_end = time.strftime("%H:%M:%S")
        status = "OK" if record.success else "FAIL"
        logger.info(
            "END %s @ %s duration=%.3fs status=%s%s%s",
            stage,
            wall_end,
            record.duration_s or 0.0,
            status,
            f" detail={record.detail}" if record.detail else "",
            f" error={record.error}" if record.error else "",
        )
        _SESSION.append(record)


def timed(stage: str) -> Callable[[F], F]:
    """Decorator for sync functions."""

    def deco(fn: F) -> F:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any):
            with timed_stage(stage):
                return fn(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return deco
