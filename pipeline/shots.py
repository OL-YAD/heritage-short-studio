"""Stage 5: Hybrid moving shots (Wan 2.2 TI2V-5B clips + oversampled Ken Burns fallback)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from pipeline import OUTPUTS_DIR, STORYBOARD_PATH, rel_path
from pipeline.assemble import compute_timeline
from pipeline.cache import StageCache, compute_input_hash
from pipeline.contract import load_storyboard
from pipeline.ffmpeg_utils import get_video_duration, run_ffmpeg
from pipeline.telemetry import RunLogger

ASPECT_SPECS: dict[str, tuple[int, int]] = {
    "9x16": (1080, 1920),
    "16x9": (1920, 1080),
}


def _zoompan_expr(preset: str, total_frames: int, out_w: int, out_h: int) -> str:
    """Build smooth oversampled FFmpeg zoompan expression with safe headroom."""
    n = max(24, total_frames)
    progress = f"(on/{n - 1})"
    if preset == "zoom_in":
        z = "min(zoom+0.0005,1.08)"
        x = "iw/2-(iw/zoom/2)"
        y = "ih*0.35-(ih/zoom*0.35)"
    elif preset == "zoom_out":
        z = f"1.08-0.07*{progress}"
        x = "iw/2-(iw/zoom/2)"
        y = "ih*0.35-(ih/zoom*0.35)"
    elif preset == "pan_right":
        z = "1.08"
        x = f"(iw-iw/zoom)*{progress}"
        y = "ih*0.35-(ih/zoom*0.35)"
    elif preset == "pan_left":
        z = "1.08"
        x = f"(iw-iw/zoom)*(1-{progress})"
        y = "ih*0.35-(ih/zoom*0.35)"
    elif preset == "tilt_up":
        z = "1.08"
        x = "iw/2-(iw/zoom/2)"
        y = f"(ih-ih/zoom)*(0.65-0.45*{progress})"
    elif preset == "tilt_down":
        z = "1.08"
        x = "iw/2-(iw/zoom/2)"
        y = f"(ih-ih/zoom)*(0.20+0.45*{progress})"
    else:  # static_breathe
        z = f"1.01+0.03*{progress}"
        x = "iw/2-(iw/zoom/2)"
        y = "ih*0.35-(ih/zoom*0.35)"
    return f"z='{z}':x='{x}':y='{y}':d={n}:s={out_w}x{out_h}"


def _aspect_crop_expr(out_w: int, out_h: int) -> str:
    """Crop source to target aspect while preserving upper-third headroom in 16:9."""
    target_ar = out_w / float(out_h)
    y_bias = 0.22 if out_w > out_h else 0.50
    return (
        f"crop='if(gt(iw/ih,{target_ar:.6f}),ih*{target_ar:.6f},iw)':"
        f"'if(gt(iw/ih,{target_ar:.6f}),ih,iw/{target_ar:.6f})':"
        f"'(iw-out_w)/2':'(ih-out_h)*{y_bias:.2f}'"
    )


def _render_ken_burns_shot(
    *,
    keyframe_path: Path,
    out_mp4: Path,
    preset: str,
    duration_sec: float,
    fps: int,
    out_w: int,
    out_h: int,
) -> None:
    """Render an oversampled jitter-free Ken Burns clip cropped cleanly to target aspect."""
    total_frames = max(fps, int(round(duration_sec * fps)))
    crop_expr = _aspect_crop_expr(out_w, out_h)
    zp = _zoompan_expr(preset, total_frames, out_w, out_h)
    vf = f"{crop_expr},scale={out_w * 2}:{out_h * 2}:flags=lanczos,zoompan={zp}:fps={fps},format=yuv420p"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        [
            "-loop",
            "1",
            "-i",
            str(keyframe_path),
            "-vf",
            vf,
            "-t",
            f"{duration_sec:.3f}",
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-an",
            str(out_mp4),
        ]
    )


def _adapt_wan22_clip(
    *,
    wan_mp4: Path,
    out_mp4: Path,
    duration_sec: float,
    fps: int,
    out_w: int,
    out_h: int,
) -> None:
    """Adapt a Wan 2.2 clip cleanly to target aspect and duration without abrupt freezes."""
    crop_expr = _aspect_crop_expr(out_w, out_h)
    src_dur = get_video_duration(wan_mp4) or duration_sec
    ratio = duration_sec / max(0.5, src_dur)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    if ratio <= 1.05:
        vf = (
            f"{crop_expr},scale={out_w}:{out_h}:flags=lanczos,fps={fps},"
            f"tpad=stop_mode=clone:stop_duration=0.5,trim=duration={duration_sec:.3f},format=yuv420p"
        )
        args = ["-i", str(wan_mp4), "-vf", vf]
    elif ratio <= 1.95:
        vf = (
            f"{crop_expr},scale={out_w}:{out_h}:flags=lanczos,"
            f"setpts={ratio:.4f}*PTS,fps={fps},"
            f"tpad=stop_mode=clone:stop_duration=0.5,trim=duration={duration_sec:.3f},format=yuv420p"
        )
        args = ["-i", str(wan_mp4), "-vf", vf]
    else:
        half_factor = max(1.0, (duration_sec + 0.1) / (2.0 * src_dur))
        fc = (
            f"[0:v]{crop_expr},scale={out_w}:{out_h}:flags=lanczos,"
            f"setpts={half_factor:.4f}*PTS,split[fwd][rev_in];"
            f"[rev_in]reverse[rev];"
            f"[fwd][rev]concat=n=2:v=1:a=0,fps={fps},"
            f"tpad=stop_mode=clone:stop_duration=0.5,trim=duration={duration_sec:.3f},format=yuv420p[vout]"
        )
        args = ["-i", str(wan_mp4), "-filter_complex", fc, "-map", "[vout]"]

    run_ffmpeg(
        [
            *args,
            "-t",
            f"{duration_sec:.3f}",
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-an",
            str(out_mp4),
        ]
    )


def export_wan22_job_spec(storyboard: dict[str, Any], outputs_dir: Path) -> Path:
    """Export prompts/keyframes manifest for Wan 2.2 TI2V-5B Kaggle/Colab execution."""
    shots_spec = []
    for s in storyboard["shots"]:
        if s["motion_backend"] == "wan22":
            shots_spec.append(
                {
                    "shot_id": s["shot_id"],
                    "keyframe": f"outputs/keyframes/{s['shot_id']}.png",
                    "motion_prompt": s["motion_prompt"],
                    "duration_sec": s["duration_sec"],
                    "seed": s["seed"],
                }
            )
    spec_path = outputs_dir / "wan_clips" / "wan22_job.json"
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(json.dumps({"model": "Wan-AI/Wan2.2-TI2V-5B", "shots": shots_spec}, indent=2), encoding="utf-8")
    return spec_path


def run_shots_stage(
    *,
    storyboard_path: Path = STORYBOARD_PATH,
    outputs_dir: Path = OUTPUTS_DIR,
    aspects: tuple[str, ...] = ("9x16", "16x9"),
    dry_run: bool = False,
    logger: RunLogger | None = None,
) -> dict[str, Any]:
    """Generate per-shot moving clips in 9:16 and 16:9 from Wan 2.2 clips or Ken Burns fallback."""
    sb = load_storyboard(storyboard_path)
    run_logger = logger or RunLogger()
    cache = StageCache(outputs_dir / ".cache")
    export_wan22_job_spec(sb, outputs_dir)

    fps = int(sb["project"]["fps"])
    timeline = compute_timeline(sb, outputs_dir / "narration")
    dur_by_id = {t["shot_id"]: float(t["duration_sec"]) for t in timeline}

    kf_dir = outputs_dir / "keyframes"
    wan_dir = outputs_dir / "wan_clips"
    shots_dir = outputs_dir / "shots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    regenerated = 0
    cached = 0
    shot_records: list[dict[str, Any]] = []

    for shot in sb["shots"]:
        sid = shot["shot_id"]
        kf_path = kf_dir / f"{sid}.png"
        wan_path = wan_dir / f"{sid}.mp4"
        use_wan = shot["motion_backend"] == "wan22" and wan_path.exists() and wan_path.stat().st_size > 0
        duration_sec = dur_by_id[sid]

        if not dry_run and not kf_path.exists() and not use_wan:
            raise FileNotFoundError(f"Missing keyframe for {sid}: {kf_path}")

        for aspect in aspects:
            out_w, out_h = ASPECT_SPECS[aspect]
            out_mp4 = shots_dir / f"{sid}_{aspect}.mp4"
            item_key = f"{sid}_{aspect}"
            ihash = compute_input_hash(
                {
                    "renderer_version": "v3_wan22_palindrome" if use_wan else "v2_headroom_22",
                    "sid": sid,
                    "aspect": aspect,
                    "duration_sec": duration_sec,
                    "fps": fps,
                    "motion_backend": "wan22" if use_wan else "ken_burns",
                    "preset": shot["ken_burns_preset"],
                    "motion_prompt": shot["motion_prompt"],
                },
                input_files=[p for p in (kf_path, wan_path if use_wan else None) if p and p.exists()],
            )
            if cache.is_fresh("shots", item_key, ihash, out_mp4):
                cached += 1
                shot_records.append({"shot_id": sid, "aspect": aspect, "backend": "wan22" if use_wan else "ken_burns", "cache_hit": True})
                continue
            if dry_run:
                continue

            t0 = time.perf_counter()
            if use_wan:
                _adapt_wan22_clip(wan_mp4=wan_path, out_mp4=out_mp4, duration_sec=duration_sec, fps=fps, out_w=out_w, out_h=out_h)
                backend_used = "wan22"
                status = "success"
            else:
                _render_ken_burns_shot(
                    keyframe_path=kf_path,
                    out_mp4=out_mp4,
                    preset=shot["ken_burns_preset"],
                    duration_sec=duration_sec,
                    fps=fps,
                    out_w=out_w,
                    out_h=out_h,
                )
                backend_used = "ken_burns"
                status = "fallback" if shot["motion_backend"] == "wan22" else "success"

            lat = (time.perf_counter() - t0) * 1000.0
            gpu_min = 0.0
            wan_log_path = wan_dir / "wan22_colab_log.json"
            if use_wan and wan_log_path.exists():
                wan_entries = json.loads(wan_log_path.read_text(encoding="utf-8"))
                match = next((e for e in wan_entries if e.get("shot_id") == sid), None)
                if match:
                    gpu_min = float(match.get("gpu_minutes", float(match.get("latency_sec", 0.0)) / 60.0))
            run_logger.log_call(
                stage="shots",
                shot_id=item_key,
                provider="wan22" if use_wan else "local_ffmpeg",
                model="Wan2.2-TI2V-5B" if use_wan else f"zoompan:{shot['ken_burns_preset']}",
                params={"aspect": aspect, "duration_sec": duration_sec, "fps": fps},
                seed=int(shot["seed"]),
                input_hash=ihash,
                latency_ms=lat,
                gpu_minutes=gpu_min if aspect == aspects[0] else 0.0,
                status=status,
                output_path=rel_path(out_mp4),
            )
            cache.record("shots", item_key, ihash, out_mp4, extra={"backend": backend_used, "duration_sec": duration_sec})
            regenerated += 1
            shot_records.append({"shot_id": sid, "aspect": aspect, "backend": backend_used, "cache_hit": False})

    print(f"[shots] regenerated={regenerated} cached={cached}")
    return {"regenerated": regenerated, "cached": cached, "clips": shot_records}
