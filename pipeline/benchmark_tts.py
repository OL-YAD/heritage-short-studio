"""Controlled TTS benchmark: Addis AI vs Gemini TTS on Amharic and Afaan Oromo."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from pipeline import OUTPUTS_DIR, ROOT_DIR, STORYBOARD_PATH, rel_path
from pipeline.cache import StageCache, compute_input_hash
from pipeline.contract import load_storyboard
from pipeline.ffmpeg_utils import normalize_to_wav
from pipeline.narration import _synthesize_addis_ai, _synthesize_gemini_tts
from pipeline.script import translate_lines_with_gemini
from pipeline.telemetry import RunLogger


def run_tts_benchmark(
    *,
    storyboard_path: Path = STORYBOARD_PATH,
    outputs_dir: Path = OUTPUTS_DIR,
    sample_shot_ids: tuple[str, ...] = ("shot_01", "shot_04", "shot_10"),
) -> dict[str, Any]:
    """Compare Addis AI vs Gemini TTS on Amharic and Afaan Oromo sample lines."""
    load_dotenv(ROOT_DIR / ".env")
    sb = load_storyboard(storyboard_path)
    logger = RunLogger()
    cache = StageCache(outputs_dir / ".cache")

    bench_dir = outputs_dir / "benchmarks"
    bench_dir.mkdir(parents=True, exist_ok=True)

    shots_by_id = {s["shot_id"]: s for s in sb["shots"]}
    sample_shots = [shots_by_id[sid] for sid in sample_shot_ids]

    # Translate sample English lines into Afaan Oromo via Gemini for cross-language ceiling test
    en_lines = [s["subtitle_en"].replace("\n", " ") for s in sample_shots]
    om_lines = translate_lines_with_gemini(
        en_lines,
        target_language_name="Afaan Oromo",
        logger=logger,
        cache=cache,
        out_path=bench_dir / "sample_om_translation.json",
    )

    results: list[dict[str, Any]] = []
    voices = sb["audio"]["voices"]

    # 1. Amharic: Gemini TTS on exact same lines (Addis AI already ran in narration stage)
    for shot in sample_shots:
        sid = shot["shot_id"]
        spk = shot["speaker"]
        vcfg = voices[spk]
        text_am = shot["narration_am"]
        out_wav = bench_dir / f"{sid}_am_gemini.wav"
        raw_wav = bench_dir / f"_{sid}_am_gemini_raw.wav"
        ihash = compute_input_hash({"bench": "am_gemini", "sid": sid, "text": text_am, "voice": vcfg["gemini_voice_name"]})
        if cache.is_fresh("bench", f"{sid}_am_gemini", ihash, out_wav):
            continue
        t0 = time.perf_counter()
        try:
            model_name, params, _ = _synthesize_gemini_tts(
                text=text_am,
                language_bcp47="am-ET",
                voice_name=vcfg["gemini_voice_name"],
                style_instruction=vcfg["style_instruction"],
                raw_path=raw_wav,
            )
            dur = normalize_to_wav(raw_wav, out_wav)
            lat = (time.perf_counter() - t0) * 1000.0
            logger.log_call(
                stage="benchmark_tts",
                shot_id=sid,
                provider="gemini",
                model=model_name,
                params={**params, "experiment": "am_gemini_vs_addis"},
                seed=None,
                input_hash=ihash,
                latency_ms=lat,
                status="success",
                output_path=rel_path(out_wav),
            )
            cache.record("bench", f"{sid}_am_gemini", ihash, out_wav, extra={"duration_sec": dur, "latency_ms": lat})
            results.append({"shot_id": sid, "lang": "am", "provider": "gemini", "model": model_name, "latency_ms": round(lat, 1), "duration_sec": round(dur, 2), "status": "success"})
        except Exception as exc:
            lat = (time.perf_counter() - t0) * 1000.0
            logger.log_call(
                stage="benchmark_tts",
                shot_id=sid,
                provider="gemini",
                model="gemini-3.8-flash-tts",
                params={"lang": "am-ET", "experiment": "am_gemini_vs_addis"},
                seed=None,
                input_hash=ihash,
                latency_ms=lat,
                status="error",
                error=f"{type(exc).__name__}: {exc}",
            )
            results.append({"shot_id": sid, "lang": "am", "provider": "gemini", "status": "error", "error": str(exc)})

    # 2. Afaan Oromo (Ceiling Experiment): Addis AI vs Gemini TTS
    for shot, text_om in zip(sample_shots, om_lines):
        sid = shot["shot_id"]
        spk = shot["speaker"]
        om_voice_addis = "om-hawi" if spk == "mother" else "om-bikila"
        gem_voice = voices[spk]["gemini_voice_name"]

        # 2a. Addis AI (om)
        out_addis = bench_dir / f"{sid}_om_addis.wav"
        raw_addis = bench_dir / f"_{sid}_om_addis.mp3"
        ihash_a = compute_input_hash({"bench": "om_addis", "sid": sid, "text": text_om, "voice": om_voice_addis})
        if not cache.is_fresh("bench", f"{sid}_om_addis", ihash_a, out_addis):
            t0 = time.perf_counter()
            try:
                model_a, params_a, cost_etb, _ = _synthesize_addis_ai(
                    text=text_om,
                    language="om",
                    voice_id=om_voice_addis,
                    speed=1.0,
                    raw_path=raw_addis,
                )
                dur_a = normalize_to_wav(raw_addis, out_addis)
                lat_a = (time.perf_counter() - t0) * 1000.0
                logger.log_call(
                    stage="benchmark_tts",
                    shot_id=sid,
                    provider="addis_ai",
                    model=model_a,
                    params={**params_a, "experiment": "ceiling_afaan_oromo"},
                    seed=None,
                    input_hash=ihash_a,
                    latency_ms=lat_a,
                    cost_etb=cost_etb,
                    cost_usd_equiv=cost_etb / 125.0,
                    status="success",
                    output_path=rel_path(out_addis),
                )
                cache.record("bench", f"{sid}_om_addis", ihash_a, out_addis, extra={"duration_sec": dur_a, "cost_etb": cost_etb})
                results.append({"shot_id": sid, "lang": "om", "provider": "addis_ai", "model": model_a, "latency_ms": round(lat_a, 1), "duration_sec": round(dur_a, 2), "cost_etb": round(cost_etb, 4), "status": "success"})
            except Exception as exc:
                results.append({"shot_id": sid, "lang": "om", "provider": "addis_ai", "status": "error", "error": str(exc)})

        # 2b. Gemini TTS (om-ET probe)
        out_gem = bench_dir / f"{sid}_om_gemini.wav"
        raw_gem = bench_dir / f"_{sid}_om_gemini.wav"
        ihash_g = compute_input_hash({"bench": "om_gemini", "sid": sid, "text": text_om, "voice": gem_voice})
        if not cache.is_fresh("bench", f"{sid}_om_gemini", ihash_g, out_gem):
            t0 = time.perf_counter()
            try:
                model_g, params_g, _ = _synthesize_gemini_tts(
                    text=text_om,
                    language_bcp47="om-ET",
                    voice_name=gem_voice,
                    style_instruction=voices[spk]["style_instruction"],
                    raw_path=raw_gem,
                )
                dur_g = normalize_to_wav(raw_gem, out_gem)
                lat_g = (time.perf_counter() - t0) * 1000.0
                logger.log_call(
                    stage="benchmark_tts",
                    shot_id=sid,
                    provider="gemini",
                    model=model_g,
                    params={**params_g, "experiment": "ceiling_afaan_oromo"},
                    seed=None,
                    input_hash=ihash_g,
                    latency_ms=lat_g,
                    status="success",
                    output_path=rel_path(out_gem),
                )
                cache.record("bench", f"{sid}_om_gemini", ihash_g, out_gem, extra={"duration_sec": dur_g})
                results.append({"shot_id": sid, "lang": "om", "provider": "gemini", "model": model_g, "latency_ms": round(lat_g, 1), "duration_sec": round(dur_g, 2), "status": "success"})
            except Exception as exc:
                lat_g = (time.perf_counter() - t0) * 1000.0
                logger.log_call(
                    stage="benchmark_tts",
                    shot_id=sid,
                    provider="gemini",
                    model="gemini-3.8-flash-tts",
                    params={"lang": "om-ET", "experiment": "ceiling_afaan_oromo"},
                    seed=None,
                    input_hash=ihash_g,
                    latency_ms=lat_g,
                    status="error",
                    error=f"{type(exc).__name__}: {exc}",
                )
                results.append({"shot_id": sid, "lang": "om", "provider": "gemini", "status": "error", "error": str(exc)})

    summary = {"om_lines": om_lines, "results": results}
    (bench_dir / "tts_benchmark.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[benchmark_tts] Completed {len(results)} probe calls -> outputs/benchmarks/tts_benchmark.json")
    return summary


if __name__ == "__main__":
    run_tts_benchmark()
