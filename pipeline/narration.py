"""Stage 2: Line-by-line narration synthesis via Addis AI and Gemini TTS."""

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
from pipeline.ffmpeg_utils import get_wav_duration, normalize_to_wav
from pipeline.telemetry import RunLogger, with_retries

GEMINI_TTS_MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")


def _synthesize_addis_ai(
    *,
    text: str,
    language: str,
    voice_id: str,
    speed: float,
    raw_path: Path,
) -> tuple[str, dict[str, Any], float, float]:
    """Synthesize speech with Addis AI Addis Voices 2 and return (model, params, cost_etb, est_sec)."""
    import addisai

    api_key = os.getenv("ADDIS_API_KEY")
    if not api_key:
        raise RuntimeError("ADDIS_API_KEY is missing from environment/.env")

    client = addisai.AddisAI(api_key=api_key, timeout=60.0)
    est = client.voice.estimate(voice_id=voice_id, text=text, language=language, output_format="mp3_44100")
    est_cost = float(est.get("estimated_cost", 0.0))
    est_sec = float(est.get("estimated_duration_seconds", 0.0))

    voice_settings = {"speed": speed} if speed != 1.0 else None

    def _call() -> Any:
        return client.voice.generate(
            voice_id=voice_id,
            text=text,
            language=language,
            output_format="mp3_44100",
            voice_settings=voice_settings,
        )

    clip = with_retries(_call, max_attempts=3, base_delay_sec=1.5)
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    clip.to_file(str(raw_path))

    usage = clip.usage or {}
    actual_cost = float(usage.get("cost", est_cost)) if isinstance(usage, dict) else est_cost
    params = {"voice_id": voice_id, "language": language, "output_format": "mp3_44100", "speed": speed}
    return "addis-voices-2", params, actual_cost, float(clip.duration_seconds or est_sec)


def _synthesize_gemini_tts(
    *,
    text: str,
    language_bcp47: str,
    voice_name: str,
    style_instruction: str,
    raw_path: Path,
) -> tuple[str, dict[str, Any], float]:
    """Synthesize speech via Gemini TTS API with fallback to lite TTS."""
    from google import genai
    from google.genai import types

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing from environment/.env")

    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    styled_prompt = f"[Voice direction: {style_instruction}]\n{text}"

    last_exc: Exception | None = None
    for model in GEMINI_TTS_MODELS:
        try:
            def _call() -> Any:
                return client.models.generate_content(
                    model=model,
                    contents=styled_prompt,
                    config=types.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types.SpeechConfig(
                            voice_config=types.VoiceConfig(
                                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                            ),
                            language_code=language_bcp47,
                        ),
                    ),
                )

            resp = with_retries(_call, max_attempts=3, base_delay_sec=2.0)
            audio_bytes = b"".join(
                part.inline_data.data
                for part in resp.candidates[0].content.parts
                if getattr(part, "inline_data", None) and part.inline_data.data
            )
            if not audio_bytes:
                raise RuntimeError(f"Empty audio payload returned by {model}")
            raw_path.parent.mkdir(parents=True, exist_ok=True)
            raw_path.write_bytes(audio_bytes)
            params = {
                "voice_name": voice_name,
                "language_bcp47": language_bcp47,
                "style_instruction": style_instruction,
            }
            return model, params, 0.0
        except Exception as exc:
            last_exc = exc
    assert last_exc is not None
    raise last_exc


def run_narration_stage(
    *,
    storyboard_path: Path = STORYBOARD_PATH,
    outputs_dir: Path = OUTPUTS_DIR,
    provider_override: str | None = None,
    dry_run: bool = False,
    logger: RunLogger | None = None,
) -> dict[str, Any]:
    """Generate per-shot narration WAV files and return measured timeline manifest."""
    load_dotenv(ROOT_DIR / ".env")
    sb = load_storyboard(storyboard_path)
    run_logger = logger or RunLogger()
    cache = StageCache(outputs_dir / ".cache")

    narration_dir = outputs_dir / "narration"
    raw_dir = narration_dir / "_raw"
    narration_dir.mkdir(parents=True, exist_ok=True)

    default_provider = provider_override or sb["audio"]["narration_provider"]
    fallback_provider = sb["audio"]["narration_fallback_provider"]
    language = sb["project"]["language"]
    language_bcp47 = sb["project"]["language_bcp47"]
    voices = sb["audio"]["voices"]

    manifest_shots: list[dict[str, Any]] = []
    regenerated = 0
    cached = 0

    for shot in sb["shots"]:
        sid = shot["shot_id"]
        speaker = shot["speaker"]
        text = shot["narration_am"].strip()
        out_wav = narration_dir / f"{sid}.wav"

        if speaker == "none" or not text:
            manifest_shots.append({"shot_id": sid, "speaker": speaker, "audio_path": None, "duration_sec": 0.0})
            continue

        voice_cfg = voices[speaker]
        primary_provider = provider_override or voice_cfg.get("provider") or default_provider
        payload = {
            "provider": primary_provider,
            "language": language,
            "language_bcp47": language_bcp47,
            "speaker": speaker,
            "voice_cfg": voice_cfg,
            "text": text,
        }
        input_hash = compute_input_hash(payload)

        if cache.is_fresh("narration", sid, input_hash, out_wav):
            dur = get_wav_duration(out_wav)
            meta = cache.read_meta("narration", sid) or {}
            manifest_shots.append(
                {
                    "shot_id": sid,
                    "speaker": speaker,
                    "provider": meta.get("extra", {}).get("provider", primary_provider),
                    "audio_path": rel_path(out_wav),
                    "duration_sec": round(dur, 3),
                    "cache_hit": True,
                }
            )
            cached += 1
            continue

        if dry_run:
            manifest_shots.append(
                {"shot_id": sid, "speaker": speaker, "provider": primary_provider, "audio_path": None, "duration_sec": 0.0, "dry_run": True}
            )
            continue

        providers_to_try = [primary_provider]
        if not provider_override and fallback_provider != primary_provider:
            providers_to_try.append(fallback_provider)

        last_exc: Exception | None = None
        for idx_p, prov in enumerate(providers_to_try):
            t0 = time.perf_counter()
            try:
                if prov == "addis_ai":
                    raw_file = raw_dir / f"{sid}_addis.mp3"
                    model_name, params, cost_etb, _ = _synthesize_addis_ai(
                        text=text,
                        language=language,
                        voice_id=voice_cfg["addis_voice_id"],
                        speed=float(voice_cfg.get("speed", 1.0)),
                        raw_path=raw_file,
                    )
                    cost_usd = cost_etb / 125.0  # approximate list reference tracked cleanly in COSTS.md
                else:
                    raw_file = raw_dir / f"{sid}_gemini.wav"
                    model_name, params, cost_etb = _synthesize_gemini_tts(
                        text=text,
                        language_bcp47=language_bcp47,
                        voice_name=voice_cfg["gemini_voice_name"],
                        style_instruction=voice_cfg["style_instruction"],
                        raw_path=raw_file,
                    )
                    cost_usd = 0.0

                dur = normalize_to_wav(raw_file, out_wav)
                latency_ms = (time.perf_counter() - t0) * 1000.0
                status = "fallback" if idx_p > 0 else "success"
                run_logger.log_call(
                    stage="narration",
                    shot_id=sid,
                    provider=prov,
                    model=model_name,
                    params=params,
                    seed=None,
                    input_hash=input_hash,
                    latency_ms=latency_ms,
                    cost_etb=cost_etb,
                    cost_usd_equiv=cost_usd,
                    status=status,
                    output_path=rel_path(out_wav),
                )
                cache.record(
                    "narration",
                    sid,
                    input_hash,
                    out_wav,
                    extra={"provider": prov, "model": model_name, "duration_sec": round(dur, 3), "cost_etb": cost_etb},
                )
                manifest_shots.append(
                    {
                        "shot_id": sid,
                        "speaker": speaker,
                        "provider": prov,
                        "model": model_name,
                        "audio_path": rel_path(out_wav),
                        "duration_sec": round(dur, 3),
                        "cache_hit": False,
                    }
                )
                regenerated += 1
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
                run_logger.log_call(
                    stage="narration",
                    shot_id=sid,
                    provider=prov,
                    model=voice_cfg["addis_voice_id"] if prov == "addis_ai" else GEMINI_TTS_MODELS[0],
                    params={"speaker": speaker},
                    seed=None,
                    input_hash=input_hash,
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                    status="error",
                    error=f"{type(exc).__name__}: {exc}",
                )
        if last_exc is not None:
            raise last_exc

    manifest = {
        "provider": default_provider,
        "regenerated": regenerated,
        "cached": cached,
        "shots": manifest_shots,
    }
    (narration_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[narration] default_provider={default_provider} regenerated={regenerated} cached={cached}")
    return manifest
