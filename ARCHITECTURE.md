# Architecture (`ARCHITECTURE.md`)

## 1. Design Philosophy: Contract-First Studio Pipeline

Every stage of *The Heritage Short* reads a single validated contract—[`storyboard.json`](storyboard.json)—and writes deterministic artifacts under [`outputs/`](outputs/) plus append-only telemetry in [`runs.jsonl`](runs.jsonl).

```mermaid
flowchart LR
    SB["storyboard.json + schema/storyboard.schema.json"] --> S1["Stage 1: script.py"]
    S1 --> S2["Stage 2: narration.py (Gemini TTS / Addis AI)"]
    S1 --> S3["Stage 3: keyframes.py (Cloudflare FLUX.2 klein 4B)"]
    S1 --> S4["Stage 4: music.py (ACE-Step 1.5 / Fallback)"]
    S2 --> T["Measured Timeline Sync"]
    S3 --> S5["Stage 5: shots.py (Wan 2.2 TI2V-5B / Ken Burns)"]
    T --> S5
    S5 --> S6["Stage 6: assemble.py (FFmpeg Mix, Duck, -14 LUFS, Subs, End Card)"]
    S4 --> S6
    S2 --> S6
    S6 --> OUT["outputs/film_9x16.mp4 + outputs/film_16x9.mp4"]
```

---

## 2. Stage Contracts & Module Boundaries

| Module | Inputs | Outputs | Determinism / Provider Boundary |
|---|---|---|---|
| `pipeline/contract.py` | `storyboard.json`, `schema/storyboard.schema.json` | Validated dict or `StoryboardValidationError` | Enforces JSON Schema Draft 2020-12 + cross-field invariants (unique IDs, valid character refs, non-empty subtitles when narrated, runtime envelope `55–95s`). |
| `pipeline/script.py` | Validated storyboard | `outputs/script_transcript.md`, optional translations | Deterministic Markdown export; optional translation uses `TEXT_MODEL_CHAIN` fallback across Gemini Flash / Lite models. |
| `pipeline/narration.py` | Per-shot `speaker`, `narration_am`, `audio.voices` | `outputs/narration/{shot_id}.wav` (`48kHz` stereo PCM), `manifest.json` | Supports `gemini` (`gemini-3.8-flash-tts` -> `gemini-3.8-flash-lite-tts`) and `addis_ai` (`Addis Voices 2` with pre-call `voice.estimate()`); supports per-speaker provider overrides and cross-provider fallback. |
| `pipeline/keyframes.py` | `character_refs[]`, `shots[].image_prompt`, `style_block` | `outputs/refs/{char_id}.png`, `outputs/keyframes/{shot_id}.png` | Generates golden character turnaround sheets first, then passes them via `image_0..image_3` multipart inputs to `@cf/black-forest-labs/flux-2-klein-4b` (falling back to text-only `flux-2-klein-4b` then `flux-1-schnell`). |
| `pipeline/music.py` | `audio.music_cue` (`caption`, `bpm`, `key`, `seed`) | `outputs/music/acestep_job.json`, `selected_score.wav` | Normalizes selected ACE-Step 1.5 candidate (`cand_01`–`cand_03` from Colab/Kaggle) or synthesizes a warm *Tizita*-pentatonic fallback bed so clean clones run without manual steps. |
| `pipeline/shots.py` | Keyframes, optional `outputs/wan_clips/{shot_id}.mp4`, timeline | `outputs/shots/{shot_id}_9x16.mp4`, `{shot_id}_16x9.mp4` | Uses `Wan 2.2 TI2V-5B` clips when present and `motion_backend == "wan22"`; otherwise renders 2x-oversampled FFmpeg `zoompan` Ken Burns motion with `y_bias=0.22` headroom preservation in `16:9`. |
| `pipeline/assemble.py` | Timeline, narration WAVs, score, procedural SFX, shot clips | `outputs/radio_cut.mp4`, `outputs/film_9x16.mp4`, `outputs/film_16x9.mp4` | Synthesizes discrete ring (`ring_1`..`ring_7`), dial, and coffee-pour cues; ducks music under voice via `sidechaincompress`; runs 2-pass `loudnorm` (`-14 LUFS`, `-1 dBTP`); burns safe-area `.ass` subtitles; appends 3.0s AI end card. |

---

## 3. Caching & Incremental Regeneration (`pipeline/cache.py`)

Each stage writes a sidecar manifest in `outputs/.cache/{stage}/{item_id}.json` containing a canonical SHA-256 `input_hash`:
- **Narration:** `sha256(provider, language, speaker, voice_cfg, text)`
- **Character Refs:** `sha256(model, full_prompt, seed, width, height)`
- **Shot Keyframes:** `sha256(model, full_prompt, seed, width, height, bytes_sha256(referenced_character_sheets))`
- **Shot Clips:** `sha256(renderer_version, shot_id, aspect, duration_sec, fps, backend, preset, motion_prompt, bytes_sha256(keyframe), bytes_sha256(wan_clip_if_present))`

Changing a single shot's `narration_am` or `image_prompt` in `storyboard.json` invalidates **only that shot** and downstream assembly—never re-running unaffected shots. Including `renderer_version` in `shots.py` guarantees filter/crop code changes also invalidate stale clips cleanly.

---

## 4. Failure Handling, Retries & Secret Hygiene (`pipeline/telemetry.py`)

- **Bounded Retries:** `with_retries()` uses exponential backoff with jitter (`max_attempts=3`, `base_delay_sec=1.5–2.0`).
- **Model & Provider Fallback Chains:**
  - Text/Translation: `gemini-3.8-flash` -> `3.7-flash` -> `3.6-flash` -> `3.5-flash` -> `3.5-flash-lite` -> `gemini-flash-latest` -> `gemma-4-31b-it`.
  - TTS: `gemini-3.8-flash-tts` -> `gemini-3.8-flash-lite-tts` -> `addis_ai` (`Addis Voices 2`).
  - Image: `flux-2-klein-4b` (multi-ref) -> `flux-2-klein-4b` (text-only) -> `flux-1-schnell`.
  - Video: `Wan 2.2 TI2V-5B` -> FFmpeg oversampled Ken Burns (`zoompan`).
- **Secrets Hygiene:** API keys stay strictly in `.env` (gitignored); `sanitize_params()` redacts any credential-like key (`api_key`, `token`, `authorization`, `secret`) before writing to `runs.jsonl`.
