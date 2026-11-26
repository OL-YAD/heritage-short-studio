# One Ring (`አንድ ጥሪ`) — The Heritage Short Studio

A contract-driven, reproducible AI filmmaking pipeline that compiles [`storyboard.json`](storyboard.json) into an **85-second Amharic short film** (`84.92s`) with **English subtitles**, procedural phone-ring & coffee-pour Foley, sidechain-ducked score, **`-14 LUFS` EBU R128 mastering**, and **dual exports (`9:16` vertical + `16:9` horizontal)**.

> *"When a student leaves home for the city, his mother gives him one rule: Don't call. Just ring. Calls cost money. One ring means you're alive."*

---

## Visual Preview & Final Deliverables

| Final Master Exports | Resolution / Spec | File Size | Direct Link |
|---|---|---|---|
| **Vertical Short (`9:16`)** | `1080x1920`, `24 fps`, `-14.09 LUFS` | `28.31 MiB` | [`outputs/film_9x16.mp4`](outputs/film_9x16.mp4) |
| **Widescreen (`16:9`)** | `1920x1080`, `24 fps`, `-14.09 LUFS` | `28.53 MiB` | [`outputs/film_16x9.mp4`](outputs/film_16x9.mp4) |
| **Audio-First Radio Cut** | `1080x1920` black-screen + `.ass` subs | `2.31 MiB` | [`outputs/radio_cut.mp4`](outputs/radio_cut.mp4) |

| Mother Reference (`mother.png`) | Son Reference (`son.png`) | Shot 01 — Departure | Shot 10 — Punchline |
|---|---|---|---|
| ![Mother turnaround sheet](outputs/refs/mother.png) | ![Son turnaround sheet](outputs/refs/son.png) | ![Shot 01 keyframe](outputs/keyframes/shot_01.png) | ![Shot 10 keyframe](outputs/keyframes/shot_10.png) |

---

## Pipeline Architecture

Every stage reads [`storyboard.json`](storyboard.json) (enforced against [`schema/storyboard.schema.json`](schema/storyboard.schema.json)), checks portable SHA-256 sidecar manifests in [`outputs/.cache/`](outputs/.cache), logs every call to [`runs.jsonl`](runs.jsonl), and fails over across providers without manual intervention.

```mermaid
flowchart LR
    SB["storyboard.json + JSON Schema"] --> S1["1. Script & Timing (script.py)"]
    S1 --> S2["2. Narration (Gemini TTS / Addis AI)"]
    S1 --> S3["3. Keyframes (FLUX.2 klein 4B + Character Refs)"]
    S1 --> S4["4. Score (ACE-Step 1.5 / Tizita Fallback)"]
    S2 --> TL["Measured WAV Timeline Sync"]
    S3 --> S5["5. Motion (Wan 2.2 Fast Hero + Oversampled Ken Burns)"]
    TL --> S5
    S5 --> S6["6. Master (Sidechain Duck, -14 LUFS, .ass Subs, End Card)"]
    S4 --> S6
    S2 --> S6
    S6 --> OUT["film_9x16.mp4 + film_16x9.mp4"]
```

---

## Model Stack & Engineering Highlights

| Stage | Primary Model / Tool | Fallback / Reliability Guard | Key Engineering Decision |
|---|---|---|---|
| **Contract & Validation** | JSON Schema Draft 2020-12 ([`contract.py`](pipeline/contract.py)) | Fails fast before any paid/API call | Enforces character refs, subtitle caps (`<=2` lines, `<=42` chars), and `55–95s` runtime |
| **Amharic Narration (`am`)** | `gemini-3.8-flash-tts` (`Charon` + `Aoede`) | `gemini-3.8-flash-lite-tts` -> `Addis Voices 2` | Native ear check favored Gemini over Addis AI on Amharic storytelling; swapped via config |
| **Cross-Language (`om`) Study** | `Addis Voices 2` (`om-bikila` / `om-hawi`) | `gemini-3.8-flash-tts` (`om-ET`) | Proved native model advantage: Gemini stretched `shot_04` in Afaan Oromo by **+48%** (`12.95s` vs `8.73s`) |
| **Keyframes & Identity** | `@cf/black-forest-labs/flux-2-klein-4b` | Text-only `klein-4b` -> `flux-1-schnell` | Conditions every shot via `image_0..3` turnaround refs; caught/fixed age drift, lamp-phone & floating cup |
| **Original Score** | `ACE-Step 1.5` (Colab T4, MIT) | Procedural *Tizita*-pentatonic WAV | Auditioned 3 T4 seeds (`28.09s` total / `0.468 GPU min`); locked `cand_01.wav` |
| **Shot Motion (`9:16` + `16:9`)** | `Wan2.2-Fast` ZeroGPU (`shot_01`, `shot_10`) + `FFmpeg` `zoompan` | Seamless Ken Burns across all shots | Added `y_bias=0.22` upper-third `16:9` headroom crop, slow-mo/palindrome adaptation & `renderer_version` hash |
| **Mixing & Mastering** | Bundled `FFmpeg 9.0.2` (`imageio-ffmpeg`) | Zero system `ffmpeg` or Node required | Discrete `ring_1..ring_7` + `dial_call` + `coffee_pour` SFX, `sidechaincompress` ducking, 2-pass `-14 LUFS`, 3.0s AI end card |

---

## Quickstart

### Prerequisites
- **Python `3.11+`** (`FFmpeg 9.0.2` is bundled inside `imageio-ffmpeg`—no global `ffmpeg` or `node` install required).
- For regenerating new shots via live APIs, copy [`.env.example`](.env.example) to `.env` and set `GEMINI_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, and optional `ADDIS_API_KEY`.

### Offline Verification (Zero API Keys Required)
Clean clones include portable SHA-256 manifests under [`outputs/.cache/`](outputs/.cache) and finished media assets, so you can verify everything immediately offline:

```powershell
# Windows (creates .venv on first run if missing)
.\run.ps1 -Mode test      # Runs 13 unit & contract tests
.\run.ps1 -Mode dry-run   # Validates storyboard & confirms 100% cache hit (0 API calls)
.\.venv\Scripts\python.exe -m pipeline.report_metrics   # Computes cost & latency from runs.jsonl
```

### Live Single-Shot Regeneration & End-to-End Build
Edit **one** field in [`storyboard.json`](storyboard.json) (e.g., `shot_08.narration_am` or `shot_05.image_prompt` + `seed`) and rebuild:

**Windows (PowerShell):**
```powershell
.\run.ps1 -Mode full      # Regenerates only the modified shot + downstream assembly
.\run.ps1 -Mode radio     # Rebuilds the black-screen audio-first Radio Cut
```

**macOS / Linux (`make`):**
```bash
make setup
make test
make validate
make film
```

Observed result on single-shot edit (`shot_08` Amharic tweak): **`regenerated=1 cached=9`** (`90%` cache hit).

---

## Measured Cost & Resource Telemetry ([`COSTS.md`](COSTS.md))
Computed directly from **100 logged calls** (`982.82 s` wall-clock API + local CPU time) in [`runs.jsonl`](runs.jsonl):
- **Cash spent:** **`$0.00`** (Google AI Studio Free Tier + Cloudflare `10,000 Neurons/day` + Colab Free T4 + HF ZeroGPU + Br 500 Addis AI signup credit).
- **Prepaid signup credit used:** **`6.8332 ETB`** (~`$0.055`, **`Br 493.17` remaining** across 13 Addis Voices 2 Amharic/Oromo calls).
- **Cloud GPU compute:** **`0.468` Colab T4 GPU minutes** (`ACE-Step 1.5`) + **`2` ZeroGPU clips** (`prithivMLmods/Wan2.2-Fast`).

---

## Documentation Index

| Document | Contents |
|---|---|
| [`DESIGN.md`](DESIGN.md) | Story intent, target personas, shot-by-shot rationale, Test 1 (Radio Cut) & Test 2 (Full Cut) audience logs |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Stage contracts, SHA-256 cache dependency keys, retry/fallback chains, secret sanitization |
| [`EXPERIMENTS.md`](EXPERIMENTS.md) | `EXP-01` through `EXP-12`: empirical benchmarks across TTS, conditioning, crops, ACE-Step & Wan 2.2 |
| [`FAILURES.md`](FAILURES.md) | `12` documented real-world failures (`503`/`404`, `flash-attn`, Python `3.13`, `12.7 GB` RAM OOM, stale cache, crop drift) & fixes |
| [`COSTS.md`](COSTS.md) | Free-tier quotas observed live, per-stage call counts, latency, ETB credit spend & USD equivalents |
| [`ETHICS.md`](ETHICS.md) | Fictional-only consent gate, Apache-2.0 / MIT model licensing, end-card & platform AI disclosure plan |
| [`REPORT.md`](REPORT.md) | Consolidated reflection report (problem, hard engineering trade-offs, Amharic vs. Oromo study, next steps) |
| [`CHALLENGE_PROGRESS.md`](CHALLENGE_PROGRESS.md) | Architecture Decision Records (`ADR-001`–`004`) & milestone status |
| [`WALKTHROUGH_GUIDE.md`](WALKTHROUGH_GUIDE.md) | `<= 5 min` walkthrough demo script (live single-shot cache regeneration) & public post template |
