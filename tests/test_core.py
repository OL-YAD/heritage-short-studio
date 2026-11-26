"""Offline unit tests for storyboard contract, content-hash cache, and telemetry."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline.cache import StageCache, compute_input_hash
from pipeline.contract import StoryboardValidationError, load_schema, validate_storyboard
from pipeline.telemetry import RunLogger, sanitize_params, with_retries


def _valid_storyboard() -> dict:
    shots = []
    for idx in range(1, 11):
        shots.append(
            {
                "shot_id": f"shot_{idx:02d}",
                "beat": f"Beat {idx}",
                "reason": "Establishes narrative pacing and visual continuity.",
                "shot_size": "medium" if idx % 2 else "close_up",
                "characters": ["mother"] if idx % 2 else ["son"],
                "duration_sec": 7.0,
                "speaker": "narrator",
                "narration_am": f"የሙከራ መስመር {idx}።",
                "subtitle_en": f"Sample line {idx}.",
                "image_prompt": "Warm sunlit Ethiopian home interior with hand-painted charm.",
                "motion_prompt": "Gentle subtle camera push-in, calm natural movement.",
                "motion_backend": "ken_burns",
                "ken_burns_preset": "zoom_in",
                "sfx_cue": "none",
                "seed": 1000 + idx,
                "keyframe_model": "@cf/black-forest-labs/flux-2-klein-4b",
            }
        )
    return {
        "schema_version": "1.0",
        "project": {
            "id": "one-ring",
            "title": "One Ring",
            "title_local": "አንድ ጥሪ",
            "logline": "A mother turns missed-call rings into a language of love.",
            "language": "am",
            "language_bcp47": "am-ET",
            "target_duration_sec": 72.5,
            "fps": 24,
            "style_block": "Warm hand-painted Ethiopian cinema illustration, soft sunlit film grain.",
        },
        "character_refs": [
            {
                "id": "mother",
                "name": "Mother",
                "description": "Warm Ethiopian mother in a white cotton netela shawl.",
                "prompt": "Character sheet front and three-quarter view of warm Ethiopian mother.",
                "seed": 42,
                "model": "@cf/black-forest-labs/flux-2-klein-4b",
            },
            {
                "id": "son",
                "name": "Son",
                "description": "Young Ethiopian university student in a dark olive jacket.",
                "prompt": "Character sheet front and three-quarter view of young Ethiopian student.",
                "seed": 43,
                "model": "@cf/black-forest-labs/flux-2-klein-4b",
            },
        ],
        "audio": {
            "narration_provider": "addis_ai",
            "narration_fallback_provider": "gemini",
            "voices": {
                "narrator": {
                    "addis_voice_id": "am-yohanes-calm",
                    "gemini_voice_name": "Charon",
                    "style_instruction": "warm, storytelling, unhurried",
                    "speed": 1.0,
                },
                "mother": {
                    "addis_voice_id": "am-meron",
                    "gemini_voice_name": "Aoede",
                    "style_instruction": "calm, loving, slightly playful",
                    "speed": 1.0,
                },
            },
            "music_cue": {
                "caption": "warm acoustic Ethiopian krar and gentle guitar underscore, nostalgic, instrumental",
                "bpm": 76,
                "key": "D minor",
                "duration_sec": 75,
                "seed": 777,
                "selected_candidate": "cand_01",
            },
        },
        "subtitles": {"language": "en", "max_lines": 2, "max_chars_per_line": 42},
        "end_card": {
            "duration_sec": 2.5,
            "title": "One Ring — አንድ ጥሪ",
            "disclosure_text": "Made with AI (Addis AI, Gemini, FLUX.2, Wan 2.2, ACE-Step 1.5)",
        },
        "shots": shots,
    }


def test_valid_storyboard_passes_schema_and_invariants() -> None:
    sb = _valid_storyboard()
    validated = validate_storyboard(sb, load_schema())
    assert len(validated["shots"]) == 10


def test_unknown_character_reference_raises() -> None:
    sb = _valid_storyboard()
    sb["shots"][0]["characters"] = ["unknown_aunt"]
    with pytest.raises(StoryboardValidationError, match="undefined character"):
        validate_storyboard(sb, load_schema())


def test_runtime_out_of_envelope_raises() -> None:
    sb = _valid_storyboard()
    for shot in sb["shots"]:
        shot["duration_sec"] = 2.0
    with pytest.raises(StoryboardValidationError, match="envelope"):
        validate_storyboard(sb, load_schema())


def test_missing_subtitle_when_narration_present_raises() -> None:
    sb = _valid_storyboard()
    sb["shots"][0]["subtitle_en"] = "   "
    with pytest.raises(StoryboardValidationError, match="subtitle_en"):
        validate_storyboard(sb, load_schema())


def test_stage_cache_invalidation_only_on_changed_hash(tmp_path: Path) -> None:
    cache = StageCache(tmp_path / ".cache")
    ref_file = tmp_path / "mother.png"
    ref_file.write_bytes(b"png-bytes-v1")
    out_file = tmp_path / "shot_01.png"
    out_file.write_bytes(b"shot-bytes")

    h1 = compute_input_hash({"prompt": "v1", "seed": 1}, [ref_file])
    cache.record("keyframes", "shot_01", h1, out_file)
    assert cache.is_fresh("keyframes", "shot_01", h1, out_file)

    # Prompt change invalidates only this hash
    h2 = compute_input_hash({"prompt": "v2", "seed": 1}, [ref_file])
    assert not cache.is_fresh("keyframes", "shot_01", h2, out_file)

    # Reference file content change also invalidates downstream hash
    ref_file.write_bytes(b"png-bytes-v2")
    h3 = compute_input_hash({"prompt": "v1", "seed": 1}, [ref_file])
    assert h3 != h1
    assert not cache.is_fresh("keyframes", "shot_01", h3, out_file)


def test_telemetry_redacts_secrets_and_appends_jsonl(tmp_path: Path) -> None:
    log_path = tmp_path / "runs.jsonl"
    logger = RunLogger(log_path=log_path, run_id="test-run")
    clean = sanitize_params({"api_key": "secret123", "nested": {"x-api-key": "abc"}, "seed": 9})
    assert clean["api_key"] == "***REDACTED***"
    assert clean["nested"]["x-api-key"] == "***REDACTED***"
    assert clean["seed"] == 9

    logger.log_call(
        stage="narration",
        shot_id="shot_01",
        provider="addis_ai",
        model="addis-voices-2",
        params={"api_key": "leak", "voice": "am-yohanes-calm"},
        seed=None,
        input_hash="abc123",
        latency_ms=420.5,
        status="success",
        cost_etb=0.42,
    )
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert row["params"]["api_key"] == "***REDACTED***"
    assert row["cost_etb"] == 0.42


def test_with_retries_recovers_after_transient_error() -> None:
    attempts = {"n": 0}
    sleeps: list[float] = []

    def flaky() -> str:
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise RuntimeError("503 temporary")
        return "ok"

    result = with_retries(flaky, max_attempts=3, base_delay_sec=0.1, sleep_fn=sleeps.append)
    assert result == "ok"
    assert attempts["n"] == 3
    assert len(sleeps) == 2


def test_per_voice_provider_override_allowed_in_schema() -> None:
    sb = _valid_storyboard()
    sb["audio"]["voices"]["narrator"]["provider"] = "gemini"
    sb["audio"]["voices"]["mother"]["provider"] = "addis_ai"
    validated = validate_storyboard(sb, load_schema())
    assert validated["audio"]["voices"]["narrator"]["provider"] == "gemini"


def test_music_job_export_and_offline_fallback(tmp_path: Path) -> None:
    from pipeline.music import run_music_stage
    from pipeline.telemetry import RunLogger

    sb_path = tmp_path / "storyboard.json"
    sb_path.write_text(json.dumps(_valid_storyboard()), encoding="utf-8")
    out_dir = tmp_path / "outputs"
    res = run_music_stage(storyboard_path=sb_path, outputs_dir=out_dir, logger=RunLogger(log_path=tmp_path / "runs.jsonl"))
    assert res["source"] == "procedural_tizita_fallback"
    assert (out_dir / "music" / "acestep_job.json").exists()
    assert (out_dir / "music" / "selected_score.wav").exists()


def test_shots_zoompan_expressions_and_dry_run(tmp_path: Path) -> None:
    from pipeline.shots import _zoompan_expr, run_shots_stage

    for preset in ("zoom_in", "zoom_out", "pan_left", "pan_right", "tilt_up", "tilt_down", "static_breathe"):
        expr = _zoompan_expr(preset, 120, 1080, 1920)
        assert "1080x1920" in expr

    sb_path = tmp_path / "storyboard.json"
    sb_path.write_text(json.dumps(_valid_storyboard()), encoding="utf-8")
    res = run_shots_stage(storyboard_path=sb_path, outputs_dir=tmp_path / "outputs", dry_run=True)
    assert (tmp_path / "outputs" / "wan_clips" / "wan22_job.json").exists()
    assert res["regenerated"] == 0


def test_ass_subtitles_and_end_card_render(tmp_path: Path) -> None:
    from PIL import Image
    from pipeline.assemble import build_ass_subtitles, render_end_card_image

    timeline = [
        {"start_sec": 0.0, "end_sec": 6.5, "subtitle_en": "Line one\nLine two"},
        {"start_sec": 6.5, "end_sec": 13.0, "subtitle_en": "Second beat"},
    ]
    ass_path = build_ass_subtitles(timeline, width=1080, height=1920, dst_path=tmp_path / "subs.ass")
    text = ass_path.read_text(encoding="utf-8")
    assert "PlayResX: 1080" in text
    assert r"Line one\NLine two" in text

    card = render_end_card_image(
        title="One Ring",
        disclosure_text="Narration: Gemini TTS\nScore: ACE-Step 1.5",
        credits="Test Creator",
        width=1080,
        height=1920,
        dst_path=tmp_path / "end_card.png",
    )
    with Image.open(card) as im:
        assert im.size == (1080, 1920)


def test_report_metrics_summarizes_runs(tmp_path: Path) -> None:
    from pipeline.report_metrics import summarize_runs

    log_path = tmp_path / "runs.jsonl"
    logger = RunLogger(log_path=log_path, run_id="r1")
    logger.log_call(
        stage="music",
        shot_id="score",
        provider="ace_step",
        model="ACE-Step-1.5",
        params={"bpm": 78},
        seed=2026,
        input_hash="h1",
        latency_ms=150.0,
        gpu_minutes=0.47,
        status="success",
    )
    summary = summarize_runs(log_path)
    assert summary["total_calls"] == 1
    assert summary["groups"][0]["total_gpu_minutes"] == 0.47


def test_subtitle_line_length_invariant_raises() -> None:
    sb = _valid_storyboard()
    sb["shots"][0]["subtitle_en"] = "This subtitle line is deliberately far too long for mobile screens."
    with pytest.raises(StoryboardValidationError, match="exceeds 42 chars"):
        validate_storyboard(sb, load_schema())


