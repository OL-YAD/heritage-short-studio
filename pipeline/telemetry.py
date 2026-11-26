"""Structured JSONL telemetry and retry helpers for model calls."""

from __future__ import annotations

import json
import random
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, TypeVar

from pipeline import RUNS_LOG_PATH

T = TypeVar("T")

SECRET_KEYS = ("api_key", "token", "authorization", "x-api-key", "secret")


def sanitize_params(params: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow copy of params with credential-like keys redacted."""
    clean: dict[str, Any] = {}
    for key, value in params.items():
        if any(marker in key.lower() for marker in SECRET_KEYS):
            clean[key] = "***REDACTED***"
        elif isinstance(value, dict):
            clean[key] = sanitize_params(value)
        else:
            clean[key] = value
    return clean


def new_run_id() -> str:
    """Generate a compact UTC timestamped run identifier."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{uuid.uuid4().hex[:6]}"


@dataclass
class RunLogger:
    """Append-only writer for model-call telemetry in runs.jsonl."""

    log_path: Path = RUNS_LOG_PATH
    run_id: str = field(default_factory=new_run_id)

    def log_call(
        self,
        *,
        stage: str,
        shot_id: str,
        provider: str,
        model: str,
        params: dict[str, Any],
        seed: int | None,
        input_hash: str,
        latency_ms: float,
        status: str,
        cost_etb: float = 0.0,
        cost_usd_equiv: float = 0.0,
        gpu_minutes: float = 0.0,
        output_path: str | None = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        """Append one model-call record to runs.jsonl and return it."""
        record = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "run_id": self.run_id,
            "stage": stage,
            "shot_id": shot_id,
            "provider": provider,
            "model": model,
            "params": sanitize_params(params),
            "seed": seed,
            "input_hash": input_hash,
            "latency_ms": round(latency_ms, 2),
            "gpu_minutes": round(gpu_minutes, 4),
            "cost_etb": round(cost_etb, 4),
            "cost_usd_equiv": round(cost_usd_equiv, 6),
            "status": status,
            "output_path": output_path,
            "error": error,
        }
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record


def with_retries(
    fn: Callable[[], T],
    *,
    max_attempts: int = 3,
    base_delay_sec: float = 1.5,
    retryable_exceptions: tuple[type[BaseException], ...] = (Exception,),
    sleep_fn: Callable[[float], None] = time.sleep,
) -> T:
    """Execute fn with bounded exponential backoff and jitter."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")
    last_exc: BaseException | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except retryable_exceptions as exc:
            last_exc = exc
            if attempt == max_attempts:
                break
            delay = base_delay_sec * (2 ** (attempt - 1)) + random.uniform(0.0, 0.4)
            sleep_fn(delay)
    assert last_exc is not None
    raise last_exc
