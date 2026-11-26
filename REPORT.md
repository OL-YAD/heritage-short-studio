# Engineering & Production Report: *One Ring* (`አንድ ጥሪ`) — The Heritage Short

| Field | Verified Specification |
|---|---|
| **Creator / Author** | Olyad Temesgen |
| **GitHub Repository** | https://github.com/OL-YAD/heritage-short-studio |
| **Primary Film Deliverables** | [`outputs/film_9x16.mp4`](outputs/film_9x16.mp4) (`1080x1920`, `28.31 MiB`), [`outputs/film_16x9.mp4`](outputs/film_16x9.mp4) (`1920x1080`, `28.53 MiB`) |
| **Audio Prototype** | [`outputs/radio_cut.mp4`](outputs/radio_cut.mp4) (`1080x1920` black-screen prototype with burned-in English subtitles, `2.31 MiB`) |
| **Runtime & Audio Spec** | `84.92s` (`24 fps`, `10` shots + `3.0s` AI end card), Amharic (`am-ET`) narration, `-14.09 LUFS` / `-0.82 dBTP` |
| **Engineering Verification** | `13/13` unit & contract tests passing (`pytest`), `--dry-run` `100%` portable cache hit (`53` manifests in `outputs/.cache/`) |
| **Compute & Spend (`runs.jsonl`)** | **`$0.00` cash** · `6.8332 ETB` free signup credit (`Br 493.17` remaining) · `0.468` Colab T4 GPU min · `2` HF ZeroGPU clips (`100` calls logged) |
| **Consent & AI Ethics** | 100% stylized fictional characters & synthetic AI voices (zero real likeness/voice cloned); Apache 2.0 & MIT stack |

---

## 1. What I Set Out to Make and For Whom

I set out to build two inseparable artifacts from a single source of truth ([`storyboard.json`](storyboard.json)):
1. An **85-second Amharic heritage short film** (*One Ring* / *አንድ ጥሪ*) engineered for dual release across vertical social platforms (`9:16`) and family/desktop screens (`16:9`).
2. A **contract-first, deterministic AI studio pipeline** capable of validating schemas, caching every stage by SHA-256 hash, regenerating single edited shots in isolation, surviving free-tier API failures, synthesizing procedural Foley SFX, and mastering broadcast-compliant `-14 LUFS` audio automatically via one command (`.\run.ps1 -Mode full` or `make film`).

### Story, Personas & Emotional Intent ([`DESIGN.md`](DESIGN.md))
- **Story Premise:** When a student leaves home for university in the city, his mother hands him a keypad phone with one rule: *"Don't call. Just ring. Calls cost money. One ring means you're alive."* One ring escalates into nine notebook-tracked rules—until seven frantic rings arrive mid-afternoon with page seven ripped out, forcing a panicked phone call that reveals Mother calmly sipping *jebena* coffee: *"Seven means call me. Now you're paying, sit down—let me talk about your aunt."*
- **Primary Audience (`9:16` Vertical):** Young Ethiopians, students, and young professionals living away from family (Telegram, TikTok, Instagram Reels, WhatsApp groups).
- **Secondary Audience (`16:9` Widescreen):** Parents and relatives on YouTube and living-room screens who immediately recognize "flashing" missed-call rules as a household language of care.

---

## 2. Shot-by-Shot Storyboard, Continuity & Execution Plan

Every shot in [`storyboard.json`](storyboard.json) carries an explicit narrative `reason`, character binding (`mother` / `son`), speaker voice assignment (`narrator` -> `Charon`, `mother` -> `Aoede`), procedural SFX cue, and motion configuration:

| Shot | Story Beat | Framing / Speaker | Procedural SFX Cue | Rendered Motion Backend (`shots.py`) | Core English Subtitle Cue |
|---|---|---|---|---|---|
| `shot_01` | Departure | Wide (`mother`, `son`) / `narrator` | `none` | **Wan2.2-Fast ZeroGPU** (`zoom_in` fallback config; `setpts` slow-mo) | *"When I left home for the city, my mother handed me a phone."* |
| `shot_02` | Rule One | MCU (`mother`) / `mother` | `none` | **FFmpeg Ken Burns** `static_breathe` *(automatic fallback from `wan22`)* | *"Don't call. Just ring. Calls cost money. One ring means you're alive."* |
| `shot_03` | Evening Habit | Medium (`son`) / `narrator` | `ring_1` | **FFmpeg Ken Burns** `pan_right` | *"So I rang once every evening. It was a perfect system."* |
| `shot_04` | Rules Two and Three | Medium (`mother`) / `narrator` | `ring_2` | **FFmpeg Ken Burns** `tilt_up` | *"Two rings: 'Have you eaten?' Three rings: 'Your aunt's here...'"* |
| `shot_05` | Nine-Rule Notebook | Insert (`son`) / `narrator` | `ring_3` | **FFmpeg Ken Burns** `zoom_in` | *"Soon there were nine rules. I studied for exams with fewer notes."* |
| `shot_06` | Seven Rings | Close-Up (`son`) / `narrator` | `ring_7` | **FFmpeg Ken Burns** `zoom_in` *(automatic fallback from `wan22`)* | *"One busy afternoon, my phone rang seven times. Seven!"* |
| `shot_07` | Missing Page Seven | Insert (`son`) / `narrator` | `none` | **FFmpeg Ken Burns** `pan_left` | *"I checked my notes. The page with number seven was missing."* |
| `shot_08` | Disaster Imagination | MCU (`son`) / `narrator` | `none` | **FFmpeg Ken Burns** `zoom_out` | *"Was someone getting married? Had the goat escaped? Was my aunt moving in?"* |
| `shot_09` | The Unthinkable Call | Close-Up (`son`) / `narrator` | `dial_call` | **FFmpeg Ken Burns** `zoom_in` | *"I panicked and called. 'What happened?' 'You rang seven times...'"* |
| `shot_10` | Coffee and Punchline | Medium (`mother`) / `mother` | `coffee_pour` | **Wan2.2-Fast ZeroGPU** (`1.35x` slow-mo forward-reverse palindrome) | *"Seven means call me. Now you're paying, sit down—let me talk about your aunt."* |

---

## 3. System Architecture, Schema Contracts & Reproducibility ([`ARCHITECTURE.md`](ARCHITECTURE.md))

### End-to-End Pipeline Data Flow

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

### Key Architectural Guarantees & ADRs ([`CHALLENGE_PROGRESS.md`](CHALLENGE_PROGRESS.md))
1. **Schema-Enforced Entry Gate ([`pipeline/contract.py`](pipeline/contract.py)):** Validates [`storyboard.json`](storyboard.json) against Draft 2020-12 [`schema/storyboard.schema.json`](schema/storyboard.schema.json) before touching external APIs—checking unique shot/character IDs, character bindings, `55–95s` runtime bounds, and subtitle caps (`<= 2` lines, `<= 42` chars/line for mobile legibility). Verified by `13` offline tests in [`tests/test_core.py`](tests/test_core.py) (`13 passed in 3.38s`).
2. **Dual TTS Routing (`ADR-001`, [`pipeline/narration.py`](pipeline/narration.py)):** Abstracts `gemini` (`gemini-3.8-flash-tts` -> `gemini-3.8-flash-lite-tts`) and `addis_ai` (`Addis Voices 2` with pre-call `voice.estimate()`) behind one contract, supporting per-speaker overrides and automatic cross-provider failover.
3. **Identity-Locked Conditioning ([`pipeline/keyframes.py`](pipeline/keyframes.py)):** Generates turnaround character sheets first ([`outputs/refs/mother.png`](outputs/refs/mother.png), [`outputs/refs/son.png`](outputs/refs/son.png)) and injects them as multipart `image_0..image_3` inputs into `@cf/black-forest-labs/flux-2-klein-4b`, keeping Mother's *netela* shawl and Son's olive jacket/curly hair stable across scenes without LoRA training.
4. **Portable SHA-256 Incremental Caching (`ADR-004`, [`pipeline/cache.py`](pipeline/cache.py)):** Stores canonical SHA-256 input digests (plus upstream image/clip file SHA-256 bytes and filter `renderer_version`) inside portable repo-relative manifests in `outputs/.cache/` (`53` JSON files, `19.05 KB`). Editing one shot's narration or prompt regenerates **only that shot**—proven live when editing `shot_08` triggered `regenerated=1 cached=9` (`90%` cache hit).
5. **Deterministic Audio Engineering & Packaging (`ADR-003`, [`pipeline/audio_fx.py`](pipeline/audio_fx.py), [`pipeline/assemble.py`](pipeline/assemble.py)):** Bundles `ffmpeg 9.0.2-essentials` via `imageio-ffmpeg` (eliminating external `ffmpeg` or Node/Remotion install issues on Windows), computes real shot durations from measured narration WAV lengths (`compute_timeline`), synthesizes `ring_1`, `ring_2`, `ring_3`, `ring_7`, `dial_call`, and `coffee_pour` SFX, applies `dynaudnorm` + `sidechaincompress` (`threshold=0.02`, `ratio=6`, `attack=250ms`, `release=1200ms`), normalizes in two passes to **`-14.09 LUFS / -0.82 dBTP`**, burns safe-area `.ass` English subtitles, and appends a Pillow-rendered `3.0s` AI disclosure end card.

---

## 4. Prototyping, Iteration & Honest Audience Findings

### Audio-First Prototyping & Visual Quality Assurance
1. **Amharic Voice Audit (`EXP-02`, [`outputs/radio_cut.mp4`](outputs/radio_cut.mp4)):** Generating all 10 shots in `Addis Voices 2` first (`8,384 ms` avg latency, `4.1665 ETB` from free signup credit) and comparing side-by-side against Gemini `3.8-flash-tts` (`5,810.4 ms` avg on benchmarked clips, `$0.00`) showed Gemini sounded warmer and more conversational for storytelling, leading to a primary switch to `gemini` with `addis_ai` retained as fallback.
2. **Colloquial Script Tightening (`EXP-06`):** Listening to `shot_08` in `radio_cut.mp4` revealed stiff phrasing (`"ወይስ አክስቴ ልትኖርብን መጣች?"`); rewriting it to `"ወይስ አክስቴ እኛ ጋር ልትኖር መጣች?"` smoothed comic pacing and rebuilt `outputs/radio_cut.mp4` (`84.9s`) via a single cached TTS regeneration.
3. **Frame-by-Frame Keyframe Repairs (`EXP-08`):** Inspecting every generated PNG caught `shot_01` age drift (12-year-old child instead of 22-year-old student), `shot_03` wiring a coiled phone cord to a desk lamp, and `shot_10` floating a coffee cup and mid-air pour stream beside the *jebena*. Rewriting those three prompts and advancing seeds (`1012`, `1034`, `1113`) repaired visual physics while keeping `7`–`9` clean shots cached.

### Honest Audience Feedback ([`DESIGN.md`](DESIGN.md) Test 1 & Test 2)
- **Test 1 (Audio-Only Radio Cut):** No written external peer replies had arrived before visual production moved into M3; M2 gating decisions came directly from the creator's native-ear audit and `shot_08` timing checks above.
- **Test 2 (Friend & Peer Viewer Feedback):** Viewers reported finding the short film **interesting** and **"a bit funny"**, responding well to the relatable missed-call premise and twist, while candidly pointing out **synthetic voice artifacts and unnatural pronunciation on some Amharic words**.
- **Engineering Interpretation:** Keeping that honest criticism front-and-center confirms a genuine limitation of zero-shot Amharic TTS: even after switching from Addis AI to Gemini `3.8-flash-tts` (which also fell back to `3.8-flash-lite-tts` on shots `05/09/10` under API throttling), certain Amharic words still carry synthetic stress/pronunciation flaws. Addressing per-word Amharic prosody cleanly is the top v1.1 priority.

---

## 5. Hardest Engineering Problems & How I Solved Them ([`FAILURES.md`](FAILURES.md))

| Failure Encountered Live | Root Cause | Concrete Resolution |
|---|---|---|
| **Gemini Text `503` & Retired `2.5-flash` `404`** (`script.py`) | Free-tier demand spikes + deprecated model ID | Built 7-model `TEXT_MODEL_CHAIN`; landed cleanly on `gemini-3.5-flash-lite` (`3,134.8 ms`). |
| **`gemini-3.8-flash-tts` Throttling** (`shots 05/09/10`) | Free-tier RPM limit mid-batch | Bounded exponential retries (`with_retries`) + auto-fallback to `gemini-3.8-flash-lite-tts` (`$0.00`) + `addis_ai`. |
| **`16:9` Headroom Slicing & Stale Cache** (`shots.py`) | Center crop clipped Mother's eyes; filter code changes didn't alter `storyboard.json` hashes | Set horizontal upper-third bias (`y_bias=0.22`), `1.08x` max zoom, and added `"renderer_version": "v2_headroom_22"` to cache keys. |
| **Colab T4 `ACE-Step-1.5` Build & API Breaks** | T4 lacks FlashAttention-2; Colab Python upgraded to `3.13.16`; `key` renamed to `keyscale` | Stripped `flash-attn`, installed via `--ignore-requires-python` with PyTorch SDPA (`pt`), filtered `dataclasses.fields`, finished 3 tracks in `28.09s`. |
| **Colab `Wan2.2-TI2V-5B` Dependency & `12.7 GB` RAM OOM** | `transformers 5.x` + dirty `diffusers` overwrite, followed by Linux OOM-kill at `Loading checkpoint shards: 5/5` | Cleaned env cleanly, then pivoted video generation to Hugging Face ZeroGPU (`prithivMLmods/Wan2.2-Fast`) while preserving FFmpeg Ken Burns fallback (`shots 02–09`). |
| **Short `3.56s` Wan 2.2 Clips & `.mp4.mp4` Naming** | `3.56s` I2V clips vs. `6.5s` / `9.5s` narration + Windows hidden file extension | Normalized clip names; upgraded `_adapt_wan22_clip` to `setpts` slow-motion (`shot_01`) and `1.35x` forward-reverse palindrome (`shot_10`) so Mother glances and smiles naturally without freezing. |

---

## 6. Suggested Practices Tested Honestly

### Practice That Beat My Instinct: **Audio-First `radio_cut.mp4` + Stills Audit Before Video**
- *Initial instinct:* Render imagery and video right away once `storyboard.json` compiled.
- *Observed outcome:* Prototyping sound first forced WAV-driven shot timing (`max(planned, wav + pad)`) that stopped `8.7s–9.2s` Amharic lines from colliding, made `shot_08` rewrites and TTS swaps `$0`/instant, and caught impossible visual physics (`shot_03` lamp-phone, `shot_10` floating cup) on cheap still frames rather than wasting GPU minutes on broken video generations.

### Practice That Surprised Us: **Cultural Instrument & Language Assumptions Must Be Tested by Ear**
- *Initial expectation:* Prompting `"Ethiopian acoustic krar ... tizita"` in `ACE-Step 1.5` would yield Ethiopian *krar*, and specialist Ethiopian TTS would automatically win across every Ethiopian language.
- *Observed outcome:*
  1. In `ACE-Step 1.5` (`EXP-11`), including `"nylon guitar"` and `"D minor"` overpowered `"krar"` / `"tizita"`, making all 3 T4 tracks (`cand_01`–`cand_03`) sound like clean Western classical acoustic guitar; `cand_01` still worked nicely once ducked (`volume=0.28`, `sidechaincompress`), teaching me to strip conflicting Western instrument/key terms in future runs.
  2. In TTS (`EXP-02` vs. `EXP-04`), creator listening preferred Gemini `3.8-flash-tts` on Amharic storytelling cadence (`shot_01`), whereas **Afaan Oromo** flipped that result dramatically.

---

## 7. Raising the Ceiling: Cross-Provider Amharic (`am`) & Afaan Oromo (`om`) Study

Using per-speaker provider routing ([`pipeline/narration.py`](pipeline/narration.py)) and a dedicated cross-language harness ([`pipeline/benchmark_tts.py`](pipeline/benchmark_tts.py), [`outputs/benchmarks/tts_benchmark.json`](outputs/benchmarks/tts_benchmark.json)), I translated 3 key beats into Qubee Afaan Oromo via `gemini-3.5-flash-lite` and evaluated both TTS platforms identically:

| Shot | Language | Addis AI (`addis-voices-2`) Duration / Latency / Credit | Gemini (`3.8-flash-tts`) Duration / Latency / Cost | Measured Finding |
|---|---|---|---|---|
| `shot_01` | Amharic (`am`) | `~5.0s` avg across 10-shot run (`8,384 ms` avg) | `6.25s` · `5,433.2 ms` · `$0.00` | Gemini judged more natural/conversational on `am` |
| `shot_04` | Amharic (`am`) | — | `9.72s` · `6,083.8 ms` · `$0.00` | Exceeds naive `8s` shot cap -> validates WAV sync |
| `shot_10` | Amharic (`am`) | — | `6.51s` · `5,914.2 ms` · `$0.00` | Clean comedic delivery (`5.81s` mean `am` latency) |
| `shot_01` | Afaan Oromo (`om`) | `3.68s` · `6,568.3 ms` · `0.4167 ETB` | `4.26s` · `3,975.1 ms` · `$0.00` | Tighter Qubee pacing on Addis AI (`+15.8%` on Gemini) |
| `shot_04` | Afaan Oromo (`om`) | **`8.73s`** · `6,848.4 ms` · `1.1667 ETB` | **`12.95s`** · `8,550.5 ms` · `$0.00` | **Gemini stretched identical `om` line by +48%** |
| `shot_10` | Afaan Oromo (`om`) | `8.92s` · `7,486.3 ms` · `1.0833 ETB` | `10.58s` · `9,866.0 ms` · `$0.00` | Addis AI held brisk natural timing (`1.66s` faster) |

**Synthesis:** Frontier general models (`gemini-3.8-flash-tts`) now deliver expressive low-cost speech in higher-resource Ethiopian languages (`am`), while native platforms (`Addis Voices 2`) retain clear morphological timing superiority on Qubee Afaan Oromo (`om`). Multi-lingual Ethiopian pipelines should route **per language**, not lock to one vendor.

---

## 8. Complete Telemetry, Cost Accounting & Ethics Compliance ([`COSTS.md`](COSTS.md), [`ETHICS.md`](ETHICS.md))

Computed directly from [`runs.jsonl`](runs.jsonl) via `python -m pipeline.report_metrics`:

| Stage | Calls | Avg Latency | Total Time | Cash Spent | Signup Credit / Cloud GPU | List-Price Equivalent |
|---|---:|---:|---:|---:|---|---|
| **Script / Translation** (`Gemini`) | `8` (`7` err, `1` ok) | `3,134.8 ms` (ok) | `132.58 s` | `$0.00` | Google AI Studio Free Tier | `< $0.001` |
| **Narration — Final Film** (`Gemini 3.8 Flash/Lite TTS`) | `11` (`7` + `4`) | `15,687 ms` | `172.56 s` | `$0.00` | Google AI Studio Free Tier | `~$0.02` |
| **Narration — Benchmark** (`Addis Voices 2` `am`) | `10` | `8,384.0 ms` | `83.84 s` | `$0.00` | `4.1665 ETB` (from `Br 500` credit) | `4.17 ETB` |
| **Cross-Language TTS Benchmark** (`am` + `om`) | `9` (`6` Gem, `3` Addis) | `6,747 ms` | `60.72 s` | `$0.00` | `2.6667 ETB` (from `Br 500` credit) | `2.67 ETB` + `~$0.01` |
| **Character Refs** (`FLUX.2 klein 4B`, `1024x1024`) | `2` | `12,490.5 ms` | `24.98 s` | `$0.00` | Cloudflare `10k Neurons/day` free | `~$0.015–$0.03` |
| **Shot Keyframes** (`FLUX.2 klein 4B`, conditioned) | `14` | `16,737.8 ms` | `234.33 s` | `$0.00` | Cloudflare `10k Neurons/day` free | `~$0.10–$0.21` |
| **Music Score** (`ACE-Step 1.5` + fallback) | `2` (`3` Colab) | `9,363 ms` (Colab) | `28.09 s` Colab | `$0.00` | **`0.468` Colab T4 GPU min** | `~$0.002` |
| **Moving Shots** (`Wan2.2-Fast` ZeroGPU + FFmpeg KB) | `44` (`4` Wan, `40` KB) | `3.96s` / `6.36s` | `270.11 s` CPU | `$0.00` | **`2` ZeroGPU hero clips** | `~$0.05` |
| **Total Logged** | **`100`** | — | **`982.82 s` + `0.47` T4 min** | **`$0.00`** | **`6.8332 ETB` credit used** (`Br 493.17` left) | **`~$0.30–$0.40` eq.** |

### Consent, Licensing & Privacy Safeguards
- **Zero-Cloning Gate:** No photo, likeness, or voice recording of any real living person appears in any keyframe, character sheet, audio stem, or video export.
- **Permissive Open Model Backbone:** Keyframes use Apache 2.0 `FLUX.2 [klein] 4B` (deliberately chosen over non-commercial 9B), video clips use Apache 2.0 `Wan 2.2`, and scoring uses MIT `ACE-Step 1.5`.
- **Secrets & Disclosure Hygiene:** Credentials live exclusively in gitignored `.env`, redacted via `sanitize_params()` before writing `runs.jsonl`, verified via secret scan (`0` tokens tracked), and disclosed via a `3.0s` visible end card plus AI-content platform labeling.

---

## 9. What I Would Build Next (v1.1 Roadmap)
1. **Amharic Word-Level Pronunciation & Mixed Routing (`shot`-by-`shot`):** Directly address the viewer feedback on synthetic word pronunciation by introducing phonetic respelling/IPA hints in `storyboard.json` and auditing each shot individually to cherry-pick `addis_ai` vs. `gemini-3.8-flash-tts` where native articulation wins.
2. **Isolated Traditional *Krar* Score + Full Hero Motion:** Re-run `ACE-Step 1.5` without `"guitar"` or Western key labels (`keyscale=''`), and upgrade `shots 02` & `06` from Ken Burns fallback to dedicated `Wan2.2` / `A100` clips.
3. **One-Command Localized Editions (`--lang am | om | ti`) & Simple Family Web UI:** Route localized scripts to their empirically verified best TTS model (`gemini` for `am`, `addis_ai` for `om`) behind a minimal upload-free web UI for recording family stories cleanly.
