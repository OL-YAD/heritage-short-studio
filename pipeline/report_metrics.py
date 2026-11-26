"""Deterministic telemetry aggregator computing measured stage metrics from runs.jsonl."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from pipeline import RUNS_LOG_PATH


def summarize_runs(log_path: Path = RUNS_LOG_PATH) -> dict[str, Any]:
    """Compute per-(stage, provider, model, status) counts, latency, and cost metrics."""
    if not log_path.exists():
        return {"total_calls": 0, "groups": []}

    rows = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    grouped: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = (
            str(row.get("stage", "")),
            str(row.get("provider", "")),
            str(row.get("model", "")),
            str(row.get("status", "")),
        )
        grouped[key].append(row)

    summary_rows = []
    for (stage, provider, model, status), items in sorted(grouped.items()):
        total_ms = sum(float(x.get("latency_ms", 0.0)) for x in items)
        total_etb = sum(float(x.get("cost_etb", 0.0)) for x in items)
        total_gpu_min = sum(float(x.get("gpu_minutes", 0.0)) for x in items)
        summary_rows.append(
            {
                "stage": stage,
                "provider": provider,
                "model": model,
                "status": status,
                "calls": len(items),
                "avg_latency_ms": round(total_ms / len(items), 1),
                "total_latency_sec": round(total_ms / 1000.0, 2),
                "total_gpu_minutes": round(total_gpu_min, 3),
                "total_cost_etb": round(total_etb, 4),
            }
        )
    return {
        "total_calls": len(rows),
        "total_wall_latency_sec": round(sum(r["total_latency_sec"] for r in summary_rows), 2),
        "total_cost_etb": round(sum(r["total_cost_etb"] for r in summary_rows), 4),
        "groups": summary_rows,
    }


if __name__ == "__main__":
    print(json.dumps(summarize_runs(), indent=2))
