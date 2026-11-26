"""Stage 1: Storyboard validation, transcript export, and optional Gemini translation."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from pipeline import OUTPUTS_DIR, ROOT_DIR, STORYBOARD_PATH, rel_path
from pipeline.cache import StageCache, compute_input_hash
from pipeline.contract import load_storyboard
from pipeline.telemetry import RunLogger, with_retries

TEXT_MODEL_CHAIN = (
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-flash-latest",
    "gemma-4-31b-it",
)


def export_script_transcript(storyboard: dict[str, Any], out_path: Path) -> Path:
    """Write a readable Markdown script table derived deterministically from storyboard.json."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    proj = storyboard["project"]
    lines = [
        f"# Script & Timing Plan: {proj['title']} ({proj['title_local']})",
        "",
        f"**Language:** `{proj['language']}` (`{proj['language_bcp47']}`) | **FPS:** `{proj['fps']}` | **Logline:** {proj['logline']}",
        "",
        "| Shot | Beat | Speaker | Planned (s) | SFX | Amharic Narration | English Subtitle |",
        "|---|---|---|---:|---|---|---|",
    ]
    total = 0.0
    for s in storyboard["shots"]:
        total += float(s["duration_sec"])
        am = s["narration_am"].replace("|", "/")
        en = s["subtitle_en"].replace("\n", " / ").replace("|", "/")
        lines.append(
            f"| `{s['shot_id']}` | {s['beat']} | `{s['speaker']}` | {s['duration_sec']:.1f} | `{s['sfx_cue']}` | {am} | {en} |"
        )
    end_sec = float(storyboard["end_card"]["duration_sec"])
    lines.extend(["", f"**Total Shots:** {len(storyboard['shots'])} | **End Card:** {end_sec:.1f}s | **Total Planned:** {total + end_sec:.1f}s"])
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def translate_lines_with_gemini(
    lines: list[str],
    *,
    target_language_name: str,
    logger: RunLogger,
    cache: StageCache,
    out_path: Path,
) -> list[str]:
    """Translate a list of narration lines using Gemini with retry + model fallback chain."""
    payload = {"target_language": target_language_name, "lines": lines, "models": list(TEXT_MODEL_CHAIN)}
    input_hash = compute_input_hash(payload)
    if cache.is_fresh("script", f"translate_{target_language_name.lower().replace(' ', '_')}", input_hash, out_path):
        import json

        return json.loads(out_path.read_text(encoding="utf-8"))

    load_dotenv(ROOT_DIR / ".env")
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing from environment/.env")

    import json
    from google import genai

    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    prompt = (
        f"Translate each numbered line below into natural, warm, conversational {target_language_name} "
        "suitable for spoken narration. Return strictly a JSON array of strings in the same order.\n\n"
        + json.dumps(lines, ensure_ascii=False)
    )

    last_exc: Exception | None = None
    for model in TEXT_MODEL_CHAIN:
        t0 = time.perf_counter()
        try:
            def _call() -> str:
                resp = client.models.generate_content(model=model, contents=prompt)
                return (resp.text or "").strip()

            raw = with_retries(_call, max_attempts=2, base_delay_sec=1.5)
            cleaned = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            translated = json.loads(cleaned)
            if not isinstance(translated, list) or len(translated) != len(lines):
                raise ValueError(f"Expected {len(lines)} translated lines, got {type(translated).__name__}")

            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(translated, indent=2, ensure_ascii=False), encoding="utf-8")
            logger.log_call(
                stage="script",
                shot_id="all",
                provider="gemini",
                model=model,
                params={"target_language": target_language_name, "line_count": len(lines)},
                seed=None,
                input_hash=input_hash,
                latency_ms=(time.perf_counter() - t0) * 1000,
                status="success",
                output_path=rel_path(out_path),
            )
            cache.record("script", f"translate_{target_language_name.lower().replace(' ', '_')}", input_hash, out_path)
            return [str(x) for x in translated]
        except Exception as exc:
            last_exc = exc
            logger.log_call(
                stage="script",
                shot_id="all",
                provider="gemini",
                model=model,
                params={"target_language": target_language_name, "line_count": len(lines)},
                seed=None,
                input_hash=input_hash,
                latency_ms=(time.perf_counter() - t0) * 1000,
                status="error",
                error=f"{type(exc).__name__}: {exc}",
            )
    assert last_exc is not None
    raise last_exc


def run_script_stage(
    storyboard_path: Path = STORYBOARD_PATH,
    outputs_dir: Path = OUTPUTS_DIR,
) -> dict[str, Any]:
    """Validate storyboard.json and export readable script transcript."""
    sb = load_storyboard(storyboard_path)
    transcript = export_script_transcript(sb, outputs_dir / "script_transcript.md")
    print(f"[script] Validated {len(sb['shots'])} shots -> {rel_path(transcript)}")
    return sb
