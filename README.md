# One Ring (`አንድ ጥሪ`) — The Heritage Short Pipeline

An end-to-end, contract-driven AI filmmaking pipeline that turns [`storyboard.json`](storyboard.json) into an **85-second Ethiopian heritage short film** in **Amharic** with **English subtitles**, procedural Foley cues, ducked score, and **dual exports (`9:16` vertical + `16:9` horizontal)**—built around strict schema validation, SHA-256 incremental caching, bounded retries/fallbacks, and complete model-call telemetry.

---

## Story

> When a student leaves home for the city, his mother gives him a simple rule: *"Don't call. Just ring. Calls cost money. One ring means you're alive."* One ring becomes nine written rules—until seven frantic rings arrive with page seven missing.

---

## Quickstart (One-Command Run from a Clean Clone)

### Prerequisites
- Python `3.11+` (`FFmpeg` is **bundled automatically** via `imageio-ffmpeg`—no separate FFmpeg or Node installation required!)
- Free API keys in `.env` (copy [`.env.example`](.env.example) -> `.env`):
  - `GEMINI_API_KEY` (Google AI Studio — script fallback & `gemini-3.8-flash-tts`)
  - `CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_API_TOKEN` (Cloudflare Workers AI — `FLUX.2 klein 4B` keyframes)
  - `ADDIS_API_KEY` *(optional)* — Ethiopian TTS comparison/fallback (`Addis Voices 2`)

### Run End-to-End

**Windows (PowerShell):**
```powershell
.\run.ps1 -Mode full
```

**macOS / Linux / Make:**
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
make film
```

**Useful Targeted Commands:**
```powershell
.\.venv\Scripts\python.exe -m pipeline.run --mode radio          # Black-screen Radio Cut (audio prototype)
.\.venv\Scripts\python.exe -m pipeline.run --mode full --dry-run # Validate contract & inspect cache hits
.\.venv\Scripts\python.exe -m pytest -v                          # Run offline unit tests
.\.venv\Scripts\python.exe -m pipeline.report_metrics            # Summarize latency & costs from runs.jsonl
```

### Live Single-Shot Regeneration (Incremental Cache)
Edit any single shot's `image_prompt`, `narration_am`, or `seed` in [`storyboard.json`](storyboard.json) and re-run `.\run.ps1 -Mode full`:
- Only the modified shot is re-called against the external API; unchanged shots hit `outputs/.cache/` with zero API spend.
- Editing a character sheet under `character_refs[]` automatically invalidates only shots referencing that character.

---

## Repository Layout

| Path | Purpose |
|---|---|
| [`storyboard.json`](storyboard.json) | Single source of truth: project style, character refs, voices, music cue, and 10 shot definitions |
| [`schema/storyboard.schema.json`](schema/storyboard.schema.json) | Draft 2020-12 JSON Schema enforced before every stage run |
| [`pipeline/`](pipeline/) | Modular stages: `contract.py`, `cache.py`, `telemetry.py`, `script.py`, `narration.py`, `keyframes.py`, `music.py`, `shots.py`, `assemble.py`, `run.py`, `report_metrics.py` |
| [`notebooks/`](notebooks/) | Colab T4 (`colab_t4_heritage_gpu.ipynb`) & Kaggle (`kaggle_gpu_assets.py`) GPU scripts for ACE-Step 1.5 & Wan 2.2 TI2V-5B |
| [`runs.jsonl`](runs.jsonl) | Append-only per-call telemetry (model, sanitized params, seed, hash, latency, cost, status) |
| [`outputs/`](outputs/) | Generated character sheets, keyframes, narration WAVs, `Wan2.2-Fast` hero clips, shot clips, `radio_cut.mp4`, `film_9x16.mp4`, `film_16x9.mp4`, and portable SHA-256 `.cache/` manifests |
| [`DESIGN.md`](DESIGN.md) | Audience, intent, shot reasons, and User Test 1 & 2 records |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Stage contracts, hash-caching rules, retries, and fallback chains |
| [`EXPERIMENTS.md`](EXPERIMENTS.md) | Structured hypothesis -> change -> result experiment log |
| [`FAILURES.md`](FAILURES.md) | Failure journal documenting real blockers and fixes |
| [`COSTS.md`](COSTS.md) | Measured latency, free-tier usage, and list-price equivalents |
| [`ETHICS.md`](ETHICS.md) | Consent gate confirmation, model licenses, and AI labelling plan |

---

## Cost Summary (Measured)
- **Out-of-pocket cash spent:** **`$0.00`** (Google AI Studio Free Tier + Cloudflare 10k Neurons/day + Colab Free T4 + Br 500 Addis AI signup credit, using `6.83 ETB` from free signup credit for benchmarks).
- **Estimated list-price equivalent:** **`~$0.25–$0.35`** across full iteration & testing (see [`COSTS.md`](COSTS.md)).
