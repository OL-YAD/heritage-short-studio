"""Deterministic content-hash caching for incremental pipeline regeneration."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline import rel_path


def file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of an input file for dependency hashing."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compute_input_hash(payload: dict[str, Any], input_files: list[Path] | None = None) -> str:
    """Compute a stable SHA-256 hash over canonical JSON payload and optional input files."""
    normalized: dict[str, Any] = {"payload": payload}
    if input_files:
        normalized["files"] = [
            {
                "name": path.name,
                "sha256": file_sha256(path) if path.exists() else "MISSING",
            }
            for path in sorted(input_files, key=lambda p: p.as_posix())
        ]
    encoded = json.dumps(normalized, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class StageCache:
    """File-backed hash manifest preventing unnecessary re-generation across stages."""

    def __init__(self, cache_root: Path) -> None:
        self.cache_root = cache_root
        self.cache_root.mkdir(parents=True, exist_ok=True)

    def _meta_path(self, stage: str, item_id: str) -> Path:
        stage_dir = self.cache_root / stage
        stage_dir.mkdir(parents=True, exist_ok=True)
        return stage_dir / f"{item_id}.json"

    def is_fresh(self, stage: str, item_id: str, input_hash: str, output_path: Path) -> bool:
        """Return True iff cached metadata hash matches and output_path exists and is non-empty."""
        if not output_path.exists() or output_path.stat().st_size == 0:
            return False
        meta_file = self._meta_path(stage, item_id)
        if not meta_file.exists():
            return False
        try:
            data = json.loads(meta_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        return data.get("input_hash") == input_hash

    def read_meta(self, stage: str, item_id: str) -> dict[str, Any] | None:
        """Read cached metadata dictionary if present and valid JSON."""
        meta_file = self._meta_path(stage, item_id)
        if not meta_file.exists():
            return None
        try:
            return json.loads(meta_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def record(
        self,
        stage: str,
        item_id: str,
        input_hash: str,
        output_path: Path,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Persist cache record after a successful stage generation."""
        record = {
            "stage": stage,
            "item_id": item_id,
            "input_hash": input_hash,
            "output_path": rel_path(output_path),
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "extra": extra or {},
        }
        meta_file = self._meta_path(stage, item_id)
        meta_file.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        return record
