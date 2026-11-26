"""Stage 3: Character reference sheets and conditioned keyframes via Cloudflare Workers AI."""

from __future__ import annotations

import base64
import io
import json
import os
import time
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from PIL import Image

from pipeline import OUTPUTS_DIR, ROOT_DIR, STORYBOARD_PATH, rel_path
from pipeline.cache import StageCache, compute_input_hash
from pipeline.contract import load_storyboard
from pipeline.telemetry import RunLogger, with_retries

FALLBACK_IMAGE_MODEL = "@cf/black-forest-labs/flux-1-schnell"


def _decode_cf_image(resp: httpx.Response) -> bytes:
    """Extract and validate raw image bytes from Cloudflare Workers AI response."""
    ct = resp.headers.get("content-type", "").lower()
    if "json" in ct:
        payload = resp.json()
        if not payload.get("success", True):
            raise RuntimeError(f"Cloudflare API error: {payload.get('errors')}")
        b64 = payload.get("result", {}).get("image")
        if not b64:
            raise RuntimeError(f"Cloudflare JSON response missing result.image: {list(payload.keys())}")
        raw = base64.b64decode(b64)
    else:
        raw = resp.content
    # Verify image parses cleanly before caching
    with Image.open(io.BytesIO(raw)) as img:
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="PNG")
        return buf.getvalue()


def _call_cloudflare_flux(
    *,
    account_id: str,
    api_token: str,
    model: str,
    prompt: str,
    width: int,
    height: int,
    seed: int,
    ref_images: list[Path] | None = None,
) -> bytes:
    """Invoke Cloudflare Workers AI FLUX.2 klein (multipart) or FLUX.1 schnell (JSON)."""
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    headers = {"Authorization": f"Bearer {api_token}"}

    def _post() -> bytes:
        if "flux-2-klein" in model:
            files: dict[str, Any] = {
                "prompt": (None, prompt),
                "width": (None, str(width)),
                "height": (None, str(height)),
                "seed": (None, str(seed)),
            }
            for idx, ref_path in enumerate((ref_images or [])[:4]):
                files[f"image_{idx}"] = (ref_path.name, ref_path.read_bytes(), "image/png")
            resp = httpx.post(url, headers=headers, files=files, timeout=90.0)
        else:
            resp = httpx.post(
                url,
                headers=headers,
                json={"prompt": prompt, "seed": seed, "steps": 4, "width": width, "height": height},
                timeout=90.0,
            )
        if resp.status_code >= 400:
            raise RuntimeError(f"HTTP {resp.status_code} from {model}: {resp.text[:400]}")
        return _decode_cf_image(resp)

    return with_retries(_post, max_attempts=3, base_delay_sec=2.0)


def _generate_with_fallback(
    *,
    account_id: str,
    api_token: str,
    primary_model: str,
    prompt: str,
    width: int,
    height: int,
    seed: int,
    ref_images: list[Path],
    stage: str,
    item_id: str,
    input_hash: str,
    out_path: Path,
    logger: RunLogger,
) -> tuple[str, dict[str, Any]]:
    """Try primary conditioned model, then unconditioned primary, then schnell fallback."""
    attempts: list[tuple[str, list[Path], str]] = [(primary_model, ref_images, "success")]
    if ref_images:
        attempts.append((primary_model, [], "fallback"))
    if primary_model != FALLBACK_IMAGE_MODEL:
        attempts.append((FALLBACK_IMAGE_MODEL, [], "fallback"))

    last_exc: Exception | None = None
    for model, refs, status_label in attempts:
        t0 = time.perf_counter()
        try:
            png_bytes = _call_cloudflare_flux(
                account_id=account_id,
                api_token=api_token,
                model=model,
                prompt=prompt,
                width=width,
                height=height,
                seed=seed,
                ref_images=refs,
            )
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(png_bytes)
            params = {
                "width": width,
                "height": height,
                "ref_count": len(refs),
                "refs": [r.name for r in refs],
                "prompt": prompt[:240],
            }
            logger.log_call(
                stage=stage,
                shot_id=item_id,
                provider="cloudflare",
                model=model,
                params=params,
                seed=seed,
                input_hash=input_hash,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                status=status_label,
                output_path=rel_path(out_path),
            )
            return model, params
        except Exception as exc:
            last_exc = exc
            logger.log_call(
                stage=stage,
                shot_id=item_id,
                provider="cloudflare",
                model=model,
                params={"width": width, "height": height, "ref_count": len(refs)},
                seed=seed,
                input_hash=input_hash,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                status="error",
                error=f"{type(exc).__name__}: {exc}",
            )
    assert last_exc is not None
    raise last_exc


def run_keyframes_stage(
    *,
    storyboard_path: Path = STORYBOARD_PATH,
    outputs_dir: Path = OUTPUTS_DIR,
    dry_run: bool = False,
    logger: RunLogger | None = None,
) -> dict[str, Any]:
    """Generate character reference sheets first, then conditioned per-shot keyframes."""
    load_dotenv(ROOT_DIR / ".env")
    sb = load_storyboard(storyboard_path)
    run_logger = logger or RunLogger()
    cache = StageCache(outputs_dir / ".cache")

    refs_dir = outputs_dir / "refs"
    kf_dir = outputs_dir / "keyframes"
    refs_dir.mkdir(parents=True, exist_ok=True)
    kf_dir.mkdir(parents=True, exist_ok=True)

    style_block = sb["project"]["style_block"]
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "")
    if not dry_run and (not account_id or not api_token):
        raise RuntimeError("CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are required for keyframes.")

    ref_paths: dict[str, Path] = {}
    ref_descs: dict[str, str] = {}
    stats = {"refs_regenerated": 0, "refs_cached": 0, "keyframes_regenerated": 0, "keyframes_cached": 0}

    # Step 1: Character reference sheets
    for ref in sb["character_refs"]:
        cid = ref["id"]
        out_png = refs_dir / f"{cid}.png"
        ref_paths[cid] = out_png
        ref_descs[cid] = ref["description"]
        w = int(ref.get("width", 1024))
        h = int(ref.get("height", 1024))
        full_prompt = f"{ref['prompt']} Style: {style_block} Clean white/parchment turnaround sheet, no text labels."
        ihash = compute_input_hash({"model": ref["model"], "prompt": full_prompt, "seed": ref["seed"], "w": w, "h": h})

        if cache.is_fresh("refs", cid, ihash, out_png):
            stats["refs_cached"] += 1
            continue
        if dry_run:
            continue

        used_model, _ = _generate_with_fallback(
            account_id=account_id,
            api_token=api_token,
            primary_model=ref["model"],
            prompt=full_prompt,
            width=w,
            height=h,
            seed=int(ref["seed"]),
            ref_images=[],
            stage="refs",
            item_id=cid,
            input_hash=ihash,
            out_path=out_png,
            logger=run_logger,
        )
        cache.record("refs", cid, ihash, out_png, extra={"model": used_model})
        stats["refs_regenerated"] += 1

    # Step 2: Conditioned shot keyframes
    for shot in sb["shots"]:
        sid = shot["shot_id"]
        out_png = kf_dir / f"{sid}.png"
        w = int(shot.get("width", 1024))
        h = int(shot.get("height", 1024))
        active_refs = [ref_paths[cid] for cid in shot["characters"] if ref_paths[cid].exists()]
        ref_context = " ".join(
            f"Keep character consistency with image_{idx} ({ref_descs[cid]})."
            for idx, cid in enumerate(shot["characters"])
        )
        full_prompt = (
            f"{shot['image_prompt']} {ref_context} "
            f"Centered balanced composition with generous margins around subject for both 9:16 and 16:9 crops. "
            f"Style: {style_block} No text, subtitles, or watermarks inside the artwork."
        )
        ihash = compute_input_hash(
            {"model": shot["keyframe_model"], "prompt": full_prompt, "seed": shot["seed"], "w": w, "h": h},
            input_files=active_refs,
        )

        if cache.is_fresh("keyframes", sid, ihash, out_png):
            stats["keyframes_cached"] += 1
            continue
        if dry_run:
            continue

        used_model, _ = _generate_with_fallback(
            account_id=account_id,
            api_token=api_token,
            primary_model=shot["keyframe_model"],
            prompt=full_prompt,
            width=w,
            height=h,
            seed=int(shot["seed"]),
            ref_images=active_refs,
            stage="keyframes",
            item_id=sid,
            input_hash=ihash,
            out_path=out_png,
            logger=run_logger,
        )
        cache.record("keyframes", sid, ihash, out_png, extra={"model": used_model, "refs": shot["characters"]})
        stats["keyframes_regenerated"] += 1

    manifest = {"stats": stats, "refs": {k: rel_path(v) for k, v in ref_paths.items()}}
    (kf_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        f"[keyframes] refs(new={stats['refs_regenerated']}, cached={stats['refs_cached']}) "
        f"shots(new={stats['keyframes_regenerated']}, cached={stats['keyframes_cached']})"
    )
    return manifest
