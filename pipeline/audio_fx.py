"""Deterministic procedural Foley/SFX and Tizita-inspired temp music bed."""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 48000


def _write_stereo_wav(path: Path, samples: list[float]) -> float:
    """Write normalized [-1, 1] mono float samples as 48kHz stereo 16-bit PCM WAV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for val in samples:
            clamped = max(-0.98, min(0.98, val))
            pcm = int(clamped * 32767)
            frames.extend(struct.pack("<hh", pcm, pcm))
        wf.writeframes(bytes(frames))
    return len(samples) / float(SAMPLE_RATE)


def _synth_ring_pulses(count: int, *, pulse_sec: float = 0.22, gap_sec: float = 0.22) -> list[float]:
    """Synthesize classic warm dual-tone mobile ring pulses."""
    samples: list[float] = []
    n_pulse = int(SAMPLE_RATE * pulse_sec)
    n_gap = int(SAMPLE_RATE * gap_sec)
    fade = int(SAMPLE_RATE * 0.015)

    for idx in range(count):
        for i in range(n_pulse):
            t = i / SAMPLE_RATE
            # Classic dual-tone chime (660 Hz + 880 Hz + soft trill)
            env = 1.0
            if i < fade:
                env = i / fade
            elif i > n_pulse - fade:
                env = (n_pulse - i) / fade
            trill = 0.85 + 0.15 * math.sin(2.0 * math.pi * 18.0 * t)
            tone = 0.55 * math.sin(2.0 * math.pi * 659.25 * t) + 0.45 * math.sin(2.0 * math.pi * 880.0 * t)
            samples.append(0.32 * env * trill * tone)
        if idx < count - 1:
            samples.extend([0.0] * n_gap)
    return samples


def _synth_dial_call() -> list[float]:
    """Synthesize brief keypad presses followed by one ringing tone."""
    samples: list[float] = []
    # 3 crisp keypad tones
    for f1, f2 in [(697.0, 1209.0), (770.0, 1336.0), (852.0, 1477.0)]:
        for i in range(int(SAMPLE_RATE * 0.09)):
            t = i / SAMPLE_RATE
            samples.append(0.20 * (math.sin(2 * math.pi * f1 * t) + math.sin(2 * math.pi * f2 * t)) * 0.5)
        samples.extend([0.0] * int(SAMPLE_RATE * 0.06))
    samples.extend([0.0] * int(SAMPLE_RATE * 0.2))
    # Ringback pulse (425 Hz)
    n_ring = int(SAMPLE_RATE * 0.85)
    for i in range(n_ring):
        t = i / SAMPLE_RATE
        env = min(1.0, i / (SAMPLE_RATE * 0.03), (n_ring - i) / (SAMPLE_RATE * 0.03))
        samples.append(0.18 * env * math.sin(2 * math.pi * 425.0 * t))
    return samples


def _synth_coffee_pour(duration_sec: float = 2.6, seed: int = 7) -> list[float]:
    """Synthesize gentle warm filtered water/coffee pouring texture."""
    rng = random.Random(seed)
    n = int(SAMPLE_RATE * duration_sec)
    samples: list[float] = []
    lp = 0.0
    lp2 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = min(1.0, t / 0.25, max(0.0, (duration_sec - t) / 0.45))
        white = rng.uniform(-1.0, 1.0)
        lp = 0.86 * lp + 0.14 * white
        lp2 = 0.72 * lp2 + 0.28 * lp
        bubble = 0.08 * math.sin(2 * math.pi * (420.0 + 180.0 * t) * t) * max(0.0, lp2)
        samples.append(0.24 * env * (lp - lp2 * 0.4 + bubble))
    return samples


def generate_sfx_cue(cue: str, dst_path: Path) -> float:
    """Create a deterministic WAV file for the requested storyboard sfx_cue."""
    if cue == "ring_1":
        samples = _synth_ring_pulses(1, pulse_sec=0.35)
    elif cue == "ring_2":
        samples = _synth_ring_pulses(2, pulse_sec=0.25, gap_sec=0.22)
    elif cue == "ring_3":
        samples = _synth_ring_pulses(3, pulse_sec=0.20, gap_sec=0.18)
    elif cue == "ring_7":
        samples = _synth_ring_pulses(7, pulse_sec=0.15, gap_sec=0.14)
    elif cue == "dial_call":
        samples = _synth_dial_call()
    elif cue == "coffee_pour":
        samples = _synth_coffee_pour()
    else:
        samples = [0.0] * int(SAMPLE_RATE * 0.2)
    return _write_stereo_wav(dst_path, samples)


def generate_temp_tizita_bed(dst_path: Path, duration_sec: float = 85.0) -> float:
    """Synthesize a gentle acoustic-like Tizita pentatonic temp bed for the Radio Cut."""
    # D-minor pentatonic / Tizita minor frequencies: D4, F4, G4, A4, C5, D5
    melody = [293.66, 349.23, 392.00, 440.00, 392.00, 349.23, 293.66, 261.63]
    bass = [146.83, 146.83, 174.61, 146.83]
    beat_sec = 60.0 / 78.0  # 78 BPM
    total_samples = int(SAMPLE_RATE * duration_sec)
    samples = [0.0] * total_samples

    step = 0
    pos = 0
    while pos < total_samples:
        note_len = int(SAMPLE_RATE * beat_sec)
        freq = melody[step % len(melody)]
        bfreq = bass[(step // 2) % len(bass)]
        for i in range(min(note_len, total_samples - pos)):
            t = i / SAMPLE_RATE
            pluck = math.exp(-3.8 * t) * (0.65 * math.sin(2 * math.pi * freq * t) + 0.22 * math.sin(4 * math.pi * freq * t))
            warm_bass = math.exp(-1.5 * t) * 0.35 * math.sin(2 * math.pi * bfreq * t)
            samples[pos + i] += 0.28 * (pluck + warm_bass)
        pos += note_len
        step += 1

    # Soft global fade in/out
    fade_in = int(SAMPLE_RATE * 1.5)
    fade_out = int(SAMPLE_RATE * 2.5)
    for i in range(min(fade_in, total_samples)):
        samples[i] *= i / fade_in
    for i in range(min(fade_out, total_samples)):
        samples[total_samples - 1 - i] *= i / fade_out

    return _write_stereo_wav(dst_path, samples)
