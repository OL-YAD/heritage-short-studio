"""Stage 4: ACE-Step 1.5 score management, normalization, and deterministic fallback."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from pipeline import OUTPUTS_DIR, ROOT_DIR, STORYBOARD_PATH, rel_path
from pipeline.audio_fx import generate_temp_tizita_bed
from pipeline.cache import StageCache, compute_input_hash
from pipeline.contract import load_storyboard
from pipeline.ffmpeg_utils import get_wav_duration, normalize_to_wav
from pipeline.telemetry import RunLogger


def export_acestep_job_spec(storyboard: dict[str, Any], music_dir: Path) -> Path:
    """Write ACE-Step 1.5 candidate parameters (3 seeds) for Kaggle/Colab execution."""
    cue = storyboard["audio"]["music_cue"]
    base_seed = int(cue["seed"])
    spec = {
        "model": "ACE-Step/Ace-Step-v1.5",
        "caption": cue["caption"],
        "instrumental": True,
        "bpm": int(cue["bpm"]),
        "key": cue["key"],
        "duration_sec": float(cue["duration_sec"]),
        "selected_candidate": cue["selected_candidate"],
        "candidates": [
            {"id": f"cand_{i:02d}", "seed": base_seed + (i - 1) * 101}
            for i in range(1, 4)
        ],
        "spotting_notes": cue.get("spotting_notes", []),
    }
    spec_path = music_dir / "acestep_job.json"
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")
    return spec_path


def _find_candidate_audio(music_dir: Path, candidate_id: str) -> Path | None:
    for ext in (".wav", ".mp3", ".flac", ".ogg"):
        p = music_dir / f"{candidate_id}{ext}"
        if p.exists() and p.stat().st_size > 0:
            return p
    return None


def run_music_stage(
    *,
    storyboard_path: Path = STORYBOARD_PATH,
    outputs_dir: Path = OUTPUTS_DIR,
    dry_run: bool = False,
    logger: RunLogger | None = None,
) -> dict[str, Any]:
    """Select and normalize ACE-Step 1.5 score candidate, or synthesize fallback underscore."""
    sb = load_storyboard(storyboard_path)
    run_logger = logger or RunLogger()
    cache = StageCache(outputs_dir / ".cache")

    music_dir = outputs_dir / "music"
    music_dir.mkdir(parents=True, exist_ok=True)
    spec_path = export_acestep_job_spec(sb, music_dir)

    cue = sb["audio"]["music_cue"]
    selected_id = cue["selected_candidate"]
    cand_file = _find_candidate_audio(music_dir, selected_id)
    out_wav = music_dir / "selected_score.wav"

    source_kind = "acestep_1_5" if cand_file else "procedural_tizita_fallback"
    ihash = compute_input_hash(
        {"cue": cue, "source_kind": source_kind},
        input_files=[cand_file] if cand_file else None,
    )

    if cache.is_fresh("music", "selected_score", ihash, out_wav):
        dur = get_wav_duration(out_wav)
        print(f"[music] Cached score ({source_kind}, {dur:.1f}s)")
        return {"source": source_kind, "audio_path": rel_path(out_wav), "duration_sec": round(dur, 2), "cache_hit": True}

    if dry_run:
        return {"source": source_kind, "spec_path": rel_path(spec_path), "dry_run": True}

    t0 = time.perf_counter()
    if cand_file is not None:
        dur = normalize_to_wav(cand_file, out_wav)
        colab_log = music_dir / "acestep_colab_log.json"
        gpu_minutes = 0.0
        colab_meta: dict[str, Any] = {}
        if colab_log.exists():
            entries = json.loads(colab_log.read_text(encoding="utf-8"))
            total_sec = sum(float(e.get("latency_sec", 0.0)) for e in entries)
            gpu_minutes = total_sec / 60.0
            colab_meta = {"colab_batch_candidates": len(entries), "colab_batch_sec": round(total_sec, 2)}
        run_logger.log_call(
            stage="music",
            shot_id="score",
            provider="ace_step",
            model="ACE-Step-1.5",
            params={"candidate": selected_id, "bpm": cue["bpm"], "key": cue["key"], **colab_meta},
            seed=int(cue["seed"]),
            input_hash=ihash,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            gpu_minutes=gpu_minutes,
            status="success",
            output_path=rel_path(out_wav),
        )
    else:
        dur = generate_temp_tizita_bed(out_wav, duration_sec=float(cue["duration_sec"]))
        run_logger.log_call(
            stage="music",
            shot_id="score",
            provider="local_ffmpeg_fallback",
            model="procedural-tizita-bed",
            params={"bpm": cue["bpm"], "key": cue["key"], "reason": "No ACE-Step candidate found in outputs/music"},
            seed=int(cue["seed"]),
            input_hash=ihash,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            status="fallback",
            output_path=rel_path(out_wav),
        )

    cache.record("music", "selected_score", ihash, out_wav, extra={"source": source_kind, "duration_sec": dur})
    print(f"[music] Ready {rel_path(out_wav)} ({source_kind}, {dur:.1f}s)")
    return {"source": source_kind, "audio_path": rel_path(out_wav), "duration_sec": round(dur, 2), "cache_hit": False}
