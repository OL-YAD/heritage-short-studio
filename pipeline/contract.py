"""Storyboard loading and strict JSON Schema + semantic invariant validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema

from pipeline import SCHEMA_PATH, STORYBOARD_PATH


class StoryboardValidationError(ValueError):
    """Raised when storyboard.json violates schema or cross-field invariants."""


def load_schema(schema_path: Path = SCHEMA_PATH) -> dict[str, Any]:
    """Load the JSON Schema from disk."""
    return json.loads(schema_path.read_text(encoding="utf-8"))


def validate_storyboard(
    storyboard: dict[str, Any],
    schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate storyboard against JSON Schema and semantic invariants."""
    active_schema = schema if schema is not None else load_schema()
    try:
        jsonschema.validate(instance=storyboard, schema=active_schema)
    except jsonschema.ValidationError as exc:
        path_str = ".".join(str(p) for p in exc.absolute_path) or "<root>"
        raise StoryboardValidationError(f"Schema error at {path_str}: {exc.message}") from exc

    _validate_invariants(storyboard)
    return storyboard


def _validate_invariants(storyboard: dict[str, Any]) -> None:
    """Enforce cross-field contract invariants not expressible in pure JSON Schema."""
    char_ids = {ref["id"] for ref in storyboard["character_refs"]}
    if len(char_ids) != len(storyboard["character_refs"]):
        raise StoryboardValidationError("Duplicate character_refs.id detected.")

    seen_shots: set[str] = set()
    total_shot_duration = 0.0
    for shot in storyboard["shots"]:
        sid = shot["shot_id"]
        if sid in seen_shots:
            raise StoryboardValidationError(f"Duplicate shot_id: {sid}")
        seen_shots.add(sid)

        unknown_chars = [cid for cid in shot["characters"] if cid not in char_ids]
        if unknown_chars:
            raise StoryboardValidationError(
                f"Shot {sid} references undefined character(s): {unknown_chars}"
            )

        if shot["speaker"] != "none" and not shot["narration_am"].strip():
            raise StoryboardValidationError(
                f"Shot {sid} has speaker={shot['speaker']!r} but empty narration_am."
            )
        if shot["narration_am"].strip() and not shot["subtitle_en"].strip():
            raise StoryboardValidationError(
                f"Shot {sid} has narration_am but empty subtitle_en."
            )
        sub_cfg = storyboard["subtitles"]
        sub_lines = shot["subtitle_en"].splitlines()
        if len(sub_lines) > int(sub_cfg["max_lines"]):
            raise StoryboardValidationError(
                f"Shot {sid} subtitle_en has {len(sub_lines)} lines (max {sub_cfg['max_lines']})."
            )
        for line in sub_lines:
            if len(line) > int(sub_cfg["max_chars_per_line"]):
                raise StoryboardValidationError(
                    f"Shot {sid} subtitle line exceeds {sub_cfg['max_chars_per_line']} chars ({len(line)}): {line!r}"
                )
        total_shot_duration += float(shot["duration_sec"])

    total_with_endcard = total_shot_duration + float(storyboard["end_card"]["duration_sec"])
    if not (55.0 <= total_with_endcard <= 95.0):
        raise StoryboardValidationError(
            f"Total planned runtime {total_with_endcard:.1f}s outside 60-90s envelope (55-95s tolerance)."
        )


def load_storyboard(
    storyboard_path: Path = STORYBOARD_PATH,
    schema_path: Path = SCHEMA_PATH,
) -> dict[str, Any]:
    """Load and validate storyboard.json before any stage executes."""
    if not storyboard_path.exists():
        raise FileNotFoundError(f"Storyboard not found: {storyboard_path}")
    data = json.loads(storyboard_path.read_text(encoding="utf-8"))
    schema = load_schema(schema_path)
    return validate_storyboard(data, schema)
