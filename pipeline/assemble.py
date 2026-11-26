"""Stage 6: Deterministic FFmpeg assembly (Radio Cut and dual-aspect 9:16 & 16:9 exports)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from pipeline import OUTPUTS_DIR, STORYBOARD_PATH, rel_path
from pipeline.audio_fx import generate_sfx_cue, generate_temp_tizita_bed
from pipeline.contract import load_storyboard
from pipeline.ffmpeg_utils import get_wav_duration, measure_loudness_pass1, run_ffmpeg


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/ebrima.ttf",
        "C:/Windows/Fonts/ebrimabd.ttf" if bold else "C:/Windows/Fonts/ebrima.ttf",
        "C:/Windows/Fonts/nyala.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def render_end_card_image(
    *,
    title: str,
    disclosure_text: str,
    credits: str,
    width: int,
    height: int,
    dst_path: Path,
) -> Path:
    """Render a crisp, high-contrast AI disclosure end card PNG with safe margins."""
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (width, height), (20, 17, 15))
    draw = ImageDraw.Draw(img)

    # Subtle warm Ethiopian border motif (green, warm gold, soft crimson hairline)
    pad = int(min(width, height) * 0.06)
    draw.rectangle([pad, pad, width - pad, height - pad], outline=(212, 168, 83), width=3)

    title_font = _load_font(int(min(width, height) * 0.055), bold=True)
    body_font = _load_font(int(min(width, height) * 0.032))
    small_font = _load_font(int(min(width, height) * 0.026))

    cx = width // 2
    cy = height // 2

    draw.text((cx, cy - int(height * 0.12)), title, fill=(246, 239, 224), font=title_font, anchor="mm")
    draw.text((cx, cy + int(height * 0.01)), "Made with AI", fill=(230, 180, 82), font=title_font, anchor="mm")

    wrapped = "\n".join(
        _wrap_text(seg, 46 if width > height else 34)
        for seg in disclosure_text.splitlines()
        if seg.strip()
    )
    draw.multiline_text((cx, cy + int(height * 0.12)), wrapped, fill=(214, 208, 198), font=body_font, anchor="mm", align="center", spacing=10)
    if credits:
        draw.text((cx, cy + int(height * 0.25)), credits, fill=(160, 154, 145), font=small_font, anchor="mm")

    img.save(dst_path)
    return dst_path


def _wrap_text(text: str, max_chars: int) -> str:
    words = text.split()
    lines: list[str] = []
    cur: list[str] = []
    for w in words:
        cand = " ".join([*cur, w])
        if len(cand) <= max_chars or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines[:3])


def _format_ass_time(sec: float) -> str:
    cs = max(0, int(round(sec * 100)))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, c = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"


def build_ass_subtitles(
    timeline: list[dict[str, Any]],
    *,
    width: int,
    height: int,
    dst_path: Path,
) -> Path:
    """Write ASS subtitle file placed cleanly inside platform-safe margins."""
    is_vertical = height > width
    font_size = 42 if is_vertical else 44
    margin_v = int(height * 0.18) if is_vertical else int(height * 0.08)
    margin_lr = int(width * 0.08)

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 1

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{font_size},&H00F8F4EC,&H000000FF,&H0012100E,&H9612100E,1,0,0,0,100,100,0,0,3,2,0,2,{margin_lr},{margin_lr},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    for item in timeline:
        sub = item["subtitle_en"].strip()
        if not sub:
            continue
        ass_text = sub.replace("\n", r"\N")
        start_s = float(item["start_sec"]) + 0.15
        end_s = max(start_s + 0.5, float(item["end_sec"]) - 0.15)
        events.append(
            f"Dialogue: 0,{_format_ass_time(start_s)},{_format_ass_time(end_s)},Default,,0,0,0,,{ass_text}"
        )

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    dst_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return dst_path


def compute_timeline(storyboard: dict[str, Any], narration_dir: Path) -> list[dict[str, Any]]:
    """Compute exact shot start/end windows so narration clips never clip or overlap."""
    cursor = 0.0
    timeline: list[dict[str, Any]] = []
    for shot in storyboard["shots"]:
        sid = shot["shot_id"]
        planned = float(shot["duration_sec"])
        wav_path = narration_dir / f"{sid}.wav"
        voice_dur = get_wav_duration(wav_path) if wav_path.exists() else 0.0
        sfx_pad = 0.7 if shot["sfx_cue"] != "none" else 0.35
        actual_dur = max(planned, voice_dur + sfx_pad + 0.35)
        entry = {
            "shot_id": sid,
            "beat": shot["beat"],
            "start_sec": round(cursor, 3),
            "duration_sec": round(actual_dur, 3),
            "end_sec": round(cursor + actual_dur, 3),
            "voice_offset_sec": round(cursor + (0.45 if shot["sfx_cue"].startswith("ring_") else 0.25), 3),
            "voice_path": wav_path if wav_path.exists() else None,
            "voice_dur_sec": round(voice_dur, 3),
            "sfx_cue": shot["sfx_cue"],
            "subtitle_en": shot["subtitle_en"],
        }
        timeline.append(entry)
        cursor += actual_dur
    return timeline


def build_soundtrack_mix(
    *,
    storyboard: dict[str, Any],
    timeline: list[dict[str, Any]],
    music_bed_path: Path,
    work_dir: Path,
    out_wav: Path,
) -> Path:
    """Mix narration, procedural SFX cues, and ducked underscore with two-pass -14 LUFS loudness."""
    work_dir.mkdir(parents=True, exist_ok=True)
    end_dur = float(storyboard["end_card"]["duration_sec"])
    total_dur = (timeline[-1]["end_sec"] if timeline else 0.0) + end_dur

    # 1. Build voice stem + SFX stem via adelay/amix
    voice_inputs: list[str] = []
    voice_filters: list[str] = []
    sfx_inputs: list[str] = []
    sfx_filters: list[str] = []

    sfx_dir = work_dir / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)

    v_idx = 0
    s_idx = 0
    for item in timeline:
        if item["voice_path"] is not None:
            voice_inputs.extend(["-i", str(item["voice_path"])])
            delay_ms = int(round(item["voice_offset_sec"] * 1000))
            voice_filters.append(f"[{v_idx}:a]adelay={delay_ms}|{delay_ms},apad=whole_dur={total_dur:.3f}[v{v_idx}]")
            v_idx += 1
        cue = item["sfx_cue"]
        if cue != "none":
            cue_wav = sfx_dir / f"{item['shot_id']}_{cue}.wav"
            generate_sfx_cue(cue, cue_wav)
            sfx_inputs.extend(["-i", str(cue_wav)])
            sfx_delay = int(round((item["start_sec"] + 0.08) * 1000))
            sfx_filters.append(f"[{s_idx}:a]adelay={sfx_delay}|{sfx_delay},volume=0.55,apad=whole_dur={total_dur:.3f}[s{s_idx}]")
            s_idx += 1

    voice_stem = work_dir / "stem_voice.wav"
    if v_idx == 0:
        run_ffmpeg(["-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total_dur:.3f}", str(voice_stem)])
    else:
        mix_labels = "".join(f"[v{i}]" for i in range(v_idx))
        fc = ";".join(voice_filters) + f";{mix_labels}amix=inputs={v_idx}:normalize=0:duration=first,dynaudnorm=f=150:g=11[vout]"
        run_ffmpeg([*voice_inputs, "-filter_complex", fc, "-map", "[vout]", "-t", f"{total_dur:.3f}", str(voice_stem)])

    sfx_stem = work_dir / "stem_sfx.wav"
    if s_idx == 0:
        run_ffmpeg(["-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total_dur:.3f}", str(sfx_stem)])
    else:
        mix_labels = "".join(f"[s{i}]" for i in range(s_idx))
        fc = ";".join(sfx_filters) + f";{mix_labels}amix=inputs={s_idx}:normalize=0:duration=first[sout]"
        run_ffmpeg([*sfx_inputs, "-filter_complex", fc, "-map", "[sout]", "-t", f"{total_dur:.3f}", str(sfx_stem)])

    # 2. Loop/trim music bed and sidechain duck under voice stem
    pre_norm = work_dir / "mix_pre_loudnorm.wav"
    duck_fc = (
        f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.3f},volume=0.28,"
        f"afade=t=in:st=0:d=1.2,afade=t=out:st={max(0.0, total_dur - 2.2):.3f}:d=2.2[mus];"
        f"[0:a]asplit=2[v_main][v_sc];"
        f"[mus][v_sc]sidechaincompress=threshold=0.02:ratio=6:attack=250:release=1200[ducked];"
        f"[v_main][ducked][2:a]amix=inputs=3:normalize=0:duration=first[mixed]"
    )
    run_ffmpeg(
        [
            "-i",
            str(voice_stem),
            "-i",
            str(music_bed_path),
            "-i",
            str(sfx_stem),
            "-filter_complex",
            duck_fc,
            "-map",
            "[mixed]",
            "-t",
            f"{total_dur:.3f}",
            str(pre_norm),
        ]
    )

    # 3. Two-pass EBU R128 loudness normalization (-14 LUFS, -1 dBTP)
    stats = measure_loudness_pass1(pre_norm, target_lufs=-14.0, true_peak=-1.0)
    af_pass2 = (
        f"loudnorm=I=-14.0:TP=-1.0:LRA=11:linear=true:"
        f"measured_I={stats['measured_I']}:measured_LRA={stats['measured_LRA']}:"
        f"measured_TP={stats['measured_TP']}:measured_thresh={stats['measured_thresh']}:"
        f"offset={stats['offset']}"
    )
    run_ffmpeg(["-i", str(pre_norm), "-af", af_pass2, "-ar", "48000", "-ac", "2", str(out_wav)])
    return out_wav


def _ass_filter_arg(ass_path: Path) -> str:
    """Escape Windows path cleanly for FFmpeg's libass subtitles filter."""
    posix = ass_path.resolve().as_posix()
    escaped = posix.replace(":", r"\:")
    return f"subtitles='{escaped}'"


def assemble_radio_cut(
    *,
    storyboard_path: Path = STORYBOARD_PATH,
    outputs_dir: Path = OUTPUTS_DIR,
) -> Path:
    """Assemble black-screen Radio Cut (narration + SFX + ducked temp Tizita bed + English subtitles)."""
    sb = load_storyboard(storyboard_path)
    narration_dir = outputs_dir / "narration"
    work_dir = outputs_dir / "_radio_work"
    work_dir.mkdir(parents=True, exist_ok=True)

    timeline = compute_timeline(sb, narration_dir)
    end_dur = float(sb["end_card"]["duration_sec"])
    total_dur = (timeline[-1]["end_sec"] if timeline else 0.0) + end_dur

    temp_bed = work_dir / "temp_tizita_bed.wav"
    generate_temp_tizita_bed(temp_bed, duration_sec=max(85.0, total_dur + 5.0))

    mix_wav = build_soundtrack_mix(
        storyboard=sb,
        timeline=timeline,
        music_bed_path=temp_bed,
        work_dir=work_dir,
        out_wav=work_dir / "radio_mix.wav",
    )

    width, height = 1080, 1920
    ass_path = build_ass_subtitles(timeline, width=width, height=height, dst_path=work_dir / "radio_subs.ass")
    end_png = render_end_card_image(
        title=sb["end_card"]["title"],
        disclosure_text=sb["end_card"]["disclosure_text"],
        credits=sb["end_card"].get("credits", ""),
        width=width,
        height=height,
        dst_path=work_dir / "end_card_9x16.png",
    )

    body_dur = timeline[-1]["end_sec"] if timeline else 60.0
    out_mp4 = outputs_dir / "radio_cut.mp4"
    fc = (
        f"[0:v]{_ass_filter_arg(ass_path)}[body];"
        f"[1:v]scale={width}:{height},setsar=1,fade=t=in:st=0:d=0.4[ec];"
        f"[body][ec]concat=n=2:v=1:a=0[vout]"
    )
    run_ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x100E0C:s={width}x{height}:r={sb['project']['fps']}:d={body_dur:.3f}",
            "-loop",
            "1",
            "-t",
            f"{end_dur:.3f}",
            "-i",
            str(end_png),
            "-i",
            str(mix_wav),
            "-filter_complex",
            fc,
            "-map",
            "[vout]",
            "-map",
            "2:a",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(out_mp4),
        ]
    )

    (work_dir / "timeline.json").write_text(
        json.dumps(timeline, indent=2, default=str, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"[assemble:radio] Built {rel_path(out_mp4)} ({total_dur:.1f}s)")
    return out_mp4


def assemble_full_films(
    *,
    storyboard_path: Path = STORYBOARD_PATH,
    outputs_dir: Path = OUTPUTS_DIR,
    aspects: tuple[tuple[str, int, int], ...] = (("9x16", 1080, 1920), ("16x9", 1920, 1080)),
) -> dict[str, Path]:
    """Assemble final 9:16 and 16:9 MP4 films with ducked score, subtitles, and AI end card."""
    sb = load_storyboard(storyboard_path)
    narration_dir = outputs_dir / "narration"
    shots_dir = outputs_dir / "shots"
    work_dir = outputs_dir / "_full_work"
    work_dir.mkdir(parents=True, exist_ok=True)

    timeline = compute_timeline(sb, narration_dir)
    end_dur = float(sb["end_card"]["duration_sec"])
    total_dur = (timeline[-1]["end_sec"] if timeline else 0.0) + end_dur

    score_path = outputs_dir / "music" / "selected_score.wav"
    if not score_path.exists():
        score_path = work_dir / "fallback_tizita_bed.wav"
        generate_temp_tizita_bed(score_path, duration_sec=max(85.0, total_dur + 5.0))

    mix_wav = build_soundtrack_mix(
        storyboard=sb,
        timeline=timeline,
        music_bed_path=score_path,
        work_dir=work_dir,
        out_wav=work_dir / "full_mix.wav",
    )

    outputs: dict[str, Path] = {}
    for aspect_name, width, height in aspects:
        clip_inputs: list[str] = []
        concat_labels: list[str] = []
        for idx, item in enumerate(timeline):
            clip = shots_dir / f"{item['shot_id']}_{aspect_name}.mp4"
            if not clip.exists():
                raise FileNotFoundError(f"Missing rendered shot clip: {clip}")
            clip_inputs.extend(["-i", str(clip)])
            concat_labels.append(f"[{idx}:v]scale={width}:{height},setsar=1[c{idx}]")

        n_clips = len(timeline)
        ass_path = build_ass_subtitles(
            timeline,
            width=width,
            height=height,
            dst_path=work_dir / f"subs_{aspect_name}.ass",
        )
        end_png = render_end_card_image(
            title=sb["end_card"]["title"],
            disclosure_text=sb["end_card"]["disclosure_text"],
            credits=sb["end_card"].get("credits", ""),
            width=width,
            height=height,
            dst_path=work_dir / f"end_card_{aspect_name}.png",
        )

        end_idx = n_clips
        aud_idx = n_clips + 1
        joined = "".join(f"[c{i}]" for i in range(n_clips))
        body_dur = timeline[-1]["end_sec"] if timeline else 60.0
        fc = (
            ";".join(concat_labels)
            + f";{joined}concat=n={n_clips}:v=1:a=0,fade=t=in:st=0:d=0.4,fade=t=out:st={max(0.0, body_dur - 0.5):.3f}:d=0.5[body_raw];"
            + f"[body_raw]{_ass_filter_arg(ass_path)}[body];"
            + f"[{end_idx}:v]scale={width}:{height},setsar=1,fade=t=in:st=0:d=0.4[ec];"
            + "[body][ec]concat=n=2:v=1:a=0[vout]"
        )

        out_mp4 = outputs_dir / f"film_{aspect_name}.mp4"
        run_ffmpeg(
            [
                *clip_inputs,
                "-loop",
                "1",
                "-t",
                f"{end_dur:.3f}",
                "-i",
                str(end_png),
                "-i",
                str(mix_wav),
                "-filter_complex",
                fc,
                "-map",
                "[vout]",
                "-map",
                f"{aud_idx}:a",
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "19",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                str(out_mp4),
            ]
        )
        outputs[aspect_name] = out_mp4
        print(f"[assemble:{aspect_name}] Built {rel_path(out_mp4)} ({total_dur:.1f}s)")

    (work_dir / "timeline.json").write_text(
        json.dumps(timeline, indent=2, default=str, ensure_ascii=False),
        encoding="utf-8",
    )
    return outputs
