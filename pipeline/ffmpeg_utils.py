"""FFmpeg discovery, probing, and deterministic subprocess helpers."""

from __future__ import annotations

import json
import re
import subprocess
import wave
from pathlib import Path

import imageio_ffmpeg


def get_video_duration(path: Path) -> float:
    """Inspect video container duration in seconds from FFmpeg stderr."""
    proc = subprocess.run(
        [get_ffmpeg_exe(), "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not match:
        return 0.0
    h, m, s = int(match.group(1)), int(match.group(2)), float(match.group(3))
    return h * 3600.0 + m * 60.0 + s


def get_ffmpeg_exe() -> str:
    """Return the path to the bundled FFmpeg executable."""
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_ffmpeg(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run FFmpeg with safe UTF-8 logging and explicit error reporting."""
    cmd = [get_ffmpeg_exe(), "-hide_banner", "-y", *args]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr[-1200:]}")
    return proc


def get_wav_duration(path: Path) -> float:
    """Measure exact duration in seconds of a PCM WAV file using stdlib wave."""
    with wave.open(str(path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate) if rate else 0.0


def normalize_to_wav(src_path: Path, dst_path: Path, *, sample_rate: int = 48000) -> float:
    """Transcode any audio file to uniform 48kHz stereo 16-bit PCM WAV and return duration."""
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        [
            "-i",
            str(src_path),
            "-ar",
            str(sample_rate),
            "-ac",
            "2",
            "-sample_fmt",
            "s16",
            str(dst_path),
        ]
    )
    return get_wav_duration(dst_path)


def measure_loudness_pass1(audio_path: Path, target_lufs: float = -14.0, true_peak: float = -1.0) -> dict[str, str]:
    """Run FFmpeg loudnorm first pass and return measured EBU R128 parameters."""
    proc = run_ffmpeg(
        [
            "-i",
            str(audio_path),
            "-af",
            f"loudnorm=I={target_lufs}:TP={true_peak}:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ]
    )
    text = proc.stderr
    start = text.rfind("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise RuntimeError(f"Could not parse loudnorm JSON from FFmpeg output:\n{text[-800:]}")
    data = json.loads(text[start : end + 1])
    return {
        "measured_I": str(data["input_i"]),
        "measured_LRA": str(data["input_lra"]),
        "measured_TP": str(data["input_tp"]),
        "measured_thresh": str(data["input_thresh"]),
        "offset": str(data["target_offset"]),
    }
