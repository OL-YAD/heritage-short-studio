# Project Report: *One Ring* (`አንድ ጥሪ`) — The Heritage Short

| Field | Value |
|---|---|
| **Author** | Olyad Temesgen |
| **Repository** | https://github.com/OL-YAD/heritage-short-studio |
| **Deliverables** | `outputs/film_9x16.mp4` (`1080x1920`, `28.31 MiB`), `outputs/film_16x9.mp4` (`1920x1080`, `28.53 MiB`), `outputs/radio_cut.mp4` (`2.31 MiB`) |
| **Runtime & Audio** | `84.92s` (`24 fps`, `10` shots + `3.0s` AI end card), Amharic narration, English subtitles, `-14.09 LUFS` / `-0.82 dBTP` |
| **Spend & Compute** | **`$0.00` cash** · `6.8332 ETB` from free signup credit (`Br 493.17` left) · `0.468` Colab T4 GPU min · `2` HF ZeroGPU clips (`100` calls in `runs.jsonl`) |
| **Consent & Ethics** | Stylized fictional characters + synthetic AI voices only (zero real likeness/voice cloned); Apache 2.0 (`FLUX.2 klein 4B`, `Wan 2.2`) & MIT (`ACE-Step 1.5`); 3.0s end card + platform AI disclosure |

---

## 1. What I Set Out to Make and For Whom
I set out to build both an **85-second Amharic short film** (*One Ring* / *አንድ ጥሪ*) and a **single-command, schema-driven AI studio pipeline** that regenerates the film reproducibly from [`storyboard.json`](storyboard.json).

- **The Story:** A true-to-life Ethiopian family memory about leaving home for the city with one rule from your mother—*"Don't call. Just ring. Calls cost money. One ring means you're alive"*—which escalates through nine notebook-tracked missed-call rules until seven frantic rings force an anxious call back, revealing Mother calmly sitting with *jebena* coffee: *"Seven means call me. Now you're paying, sit down—let me talk about your aunt."*
- **Target Audience:** Young Ethiopians living away from home (`9:16` vertical for Telegram, TikTok, Instagram Reels, WhatsApp) and parents/relatives (`16:9` horizontal for YouTube/family viewing) who instantly recognize missed-call codes as a quiet language of care.
- **Intended Impact:** Immediate laughter of recognition followed by warmth—the kind of story a viewer immediately forwards to their mother or sibling.

---

## 2. What I Learned From Prototyping & Audience Testing
*Before generating images or video, I prototyped the story audio-first as an `85s` black-screen Radio Cut ([`outputs/radio_cut.mp4`](outputs/radio_cut.mp4)) and audited Amharic cadence and phrasing:*

1. **Voice & Colloquial Phrasing Changes:**
   - Listening side-by-side in Amharic across **Addis AI (`Addis Voices 2`)** and **Gemini `gemini-3.8-flash-tts`** (`shot_01`, `shot_04`, `shot_10`), Gemini sounded noticeably more conversational and natural, prompting a switch to `gemini` as primary narrator while keeping `addis_ai` as automatic fallback.
   - Reviewing `shot_08` led to editing `"ወይስ አክስቴ ልትኖርብን መጣች?"` to the more natural `"ወይስ አክስቴ እኛ ጋር ልትኖር መጣች?"`. Re-running the pipeline verified SHA-256 incremental caching: **`regenerated=1 cached=9`** (`90%` cache hit).
2. **Audience Feedback ([`DESIGN.md`](DESIGN.md) Test 1 & Test 2):**
   - **Test 1 (Radio Cut):** Proceeded on creator native-ear audition (`Addis AI` vs `Gemini TTS`, plus the `shot_08` colloquial Amharic rewrite); zero external written Test 1 replies arrived before moving to visual generation.
   - **Test 2 (Viewer Feedback Reported):** Viewers found the film **interesting** and **"a bit funny"**, enjoying the relatable family premise, while candidly noting **occasional synthetic voice issues and unnatural pronunciation on some Amharic words**. Rather than masking that critique, this confirms our main audio finding: mixed `gemini-3.8-flash-tts` / `3.8-flash-lite-tts` synthesis still stumbles on specific Amharic words, making native phonetic spot-overrides and selective per-shot `addis_ai` routing the highest-leverage v1.1 upgrade.

---

## 3. Hardest Engineering Problems & How I Solved Them

### A. Visual Identity, Physics Artifacts & Dual-Aspect Headroom Across 10 Shots
- **Problem:** Independent keyframe prompts caused character drift (`shot_01` turned a 22-year-old student into a young boy), impossible props (`shot_03` wired a corded telephone handset to a desk lamp), and broken physics (`shot_10` floated a coffee cup in mid-air beside the *jebena*). Worse, center-cropping `1024x1024` squares to `16:9` sliced Mother's eyes and forehead off in `shot_10`, and fixing `pipeline/shots.py` initially hit a **stale cache** (`cached=20`) because the hash only watched `storyboard.json`.
- **Solution:**
  1. Generated two turnaround sheets ([`outputs/refs/mother.png`](outputs/refs/mother.png), [`outputs/refs/son.png`](outputs/refs/son.png)) first and passed them via multipart `image_0..image_3` conditioning to `@cf/black-forest-labs/flux-2-klein-4b`, hashing the reference file bytes into each shot's cache key ([`pipeline/cache.py`](pipeline/cache.py)).
  2. Audited every frame visually and repaired only affected shots (`shot_01`, `shot_03`, `shot_10`, keeping 6–9 cached).
  3. Added upper-third `16:9` crop weighting (`y_bias=0.22`), `1.08x` max Ken Burns zoom, and `"renderer_version": "v2_headroom_22"` to [`pipeline/shots.py`](pipeline/shots.py) so FFmpeg filter edits deterministically invalidate stale clips.

### B. Free-Tier API Failures, Colab `12.7 GB` RAM OOM & Short-Clip Motion Adaptation
- **Problem:** Under free-tier load, `gemini-3.8/3.7/3.6/3.5-flash` returned `503 UNAVAILABLE`, `gemini-2.5-flash` returned `404 NOT_FOUND` (retired), `gemini-3.8-flash-tts` throttled mid-run on shots `05/09/10`, Colab T4 broke `ACE-Step-1.5` (`flash-attn` build failure, Python `3.13.16` restriction, `key` renamed to `keyscale`), and loading `Wan2.2-TI2V-5B-Diffusers` crashed Colab's `12.7 GB` system RAM during checkpoint shard loading (`5/5`).
- **Solution:**
  1. Implemented multi-model fallback chains in [`pipeline/script.py`](pipeline/script.py) (`gemini-3.5-flash-lite` succeeded in `3,134.8 ms`) and [`pipeline/narration.py`](pipeline/narration.py) (`3.8-flash-tts` -> `3.8-flash-lite-tts` -> `addis_ai`).
  2. Stripped `flash-attn` and `--ignore-requires-python` in [`notebooks/colab_t4_heritage_gpu.ipynb`](notebooks/colab_t4_heritage_gpu.ipynb), generating 3 `ACE-Step 1.5` scores in **`28.09s` (`0.468 GPU min`)** and locking `cand_01.wav`.
  3. Pivoted hero video generation (`shot_01`, `shot_10`) to Hugging Face ZeroGPU (`prithivMLmods/Wan2.2-Fast`), upgrading `_adapt_wan22_clip` in [`pipeline/shots.py`](pipeline/shots.py) with `setpts` slow-motion (`<=1.95x`) and seamless palindrome reversal (`>1.95x`) so `3.56s` clips fit `6.5s` and `9.5s` shots without awkward still-frame freezes while Ken Burns cleanly covers `shots 02–09`.

---

## 4. Suggested Practices Tested Honestly

### Practice That Beat My Instinct: **Audio-First Radio Cut + Frame Inspection Before Video**
- *Initial instinct:* Start rendering keyframes and motion clips as soon as the script is written.
- *Evidence:* Prototyping `radio_cut.mp4` first forced **measured WAV duration timing** (`compute_timeline`) rather than fixed `6s` guesses—preventing clipped Amharic narration on `8.7s–9.2s` lines—and let me swap TTS providers and revise `shot_08` at zero image/video cost. Inspecting every `FLUX.2` still before animating similarly caught age drift, lamp-phone artifacts, and floating cups while edits cost 1–3 image calls instead of full video passes.

### Practice That Did Not Work as Expected: **Assuming Cultural Timbre & Language Fidelity From Prompts Alone**
- *Initial expectation:* Prompting `"Ethiopian acoustic krar ... tizita"` in `ACE-Step 1.5` would yield *krar* timbre, and Ethiopian-specialist `Addis Voices 2` would beat Gemini TTS on Amharic storytelling.
- *Evidence:* Both instincts failed empirical listening. Pairing `"nylon guitar"` and `"D minor"` with `"krar"` pushed all three `ACE-Step 1.5` outputs (`cand_01`–`cand_03`) toward Western classical guitar. Meanwhile, native listening showed Gemini `3.8-flash-tts` was more conversational on Amharic (`shot_01`), whereas Afaan Oromo (`EXP-04`) reversed the advantage cleanly.

---

## 5. Raising the Ceiling: Cross-Provider Amharic (`am`) & Afaan Oromo (`om`) Study
To avoid single-provider bias across Ethiopian languages, [`pipeline/narration.py`](pipeline/narration.py) supports per-speaker provider overrides and [`pipeline/benchmark_tts.py`](pipeline/benchmark_tts.py) benchmarked both engines on identical translated text ([`outputs/benchmarks/tts_benchmark.json`](outputs/benchmarks/tts_benchmark.json)):

| Shot | Language | Addis AI (`addis-voices-2`) Duration / Latency / Cost | Gemini (`3.8-flash-tts`) Duration / Latency / Cost | Observation |
|---|---|---|---|---|
| `shot_01` | Amharic (`am`) | `~5.0s` avg across 10-shot run (`8,384 ms` avg) | `6.25s` · `5,433.2 ms` · `$0.00` | Gemini sounded noticeably more natural for storytelling |
| `shot_04` | Amharic (`am`) | — | `9.72s` · `6,083.8 ms` · `$0.00` | Exceeds `8s` shot guess -> justifies WAV-driven timing |
| `shot_01` | Afaan Oromo (`om`) | `3.68s` · `6,568.3 ms` · `0.4167 ETB` | `4.26s` · `3,975.1 ms` · `$0.00` | Slightly tighter cadence on Addis AI (`+15.8%` longer on Gemini) |
| `shot_04` | Afaan Oromo (`om`) | **`8.73s`** · `6,848.4 ms` · `1.1667 ETB` | **`12.95s`** · `8,550.5 ms` · `$0.00` | **Gemini stretched Qubee Oromo pacing by +48%** |
| `shot_10` | Afaan Oromo (`om`) | `8.92s` · `7,486.3 ms` · `1.0833 ETB` | `10.58s` · `9,866.0 ms` · `$0.00` | Addis AI held natural pace and finished `2.4s` faster |

**Engineering takeaway:** Global frontier models (`gemini-3.8-flash-tts`) are competitive or stronger on higher-resource Ethiopian languages like Amharic (`$0.00`), while specialist local engines (`Addis Voices 2`, `5 ETB/min`) preserve significantly tighter prosody on lower-resource Latin-orthography languages like Afaan Oromo (`om`).

---

## 6. Measured Telemetry, Cost & Ethics Summary ([`COSTS.md`](COSTS.md), [`ETHICS.md`](ETHICS.md))

| Stage | Calls (`runs.jsonl`) | Total Wall Time | Measured Cost | List-Price Equivalent |
|---|---:|---:|---:|---|
| Script / Translation (`Gemini`) | `8` (`7` err, `1` ok) | `132.58 s` | `$0.00` | `< $0.001` |
| Narration (`Gemini TTS` + `Addis AI` Amharic run) | `21` (`11` Gem, `10` Addis) | `256.40 s` | `4.1665 ETB` credit | `4.17 ETB` + `~$0.02` |
| TTS Benchmark (`am` + `om`) | `9` (`6` Gem, `3` Addis) | `60.72 s` | `2.6667 ETB` credit | `2.67 ETB` + `~$0.01` |
| Character Refs + Shot Keyframes (`FLUX.2 klein 4B`) | `16` (`2` refs, `14` shots) | `259.31 s` | `$0.00` | `~$0.12–$0.24` |
| Music (`ACE-Step 1.5` + fallback) | `2` logged (`3` Colab runs) | `28.09 s` Colab (`0.468` T4 min) | `$0.00` | `~$0.002` |
| Shots (`Wan2.2-Fast` ZeroGPU adapt + Ken Burns) | `44` (`4` Wan, `40` KB) | `270.11 s` CPU | `$0.00` | `~$0.05` ZeroGPU eq. |
| **Total Across Iterations** | **`100`** | **`982.82 s` (`16.4 min`) + `0.47` T4 min** | **`$0.00` cash (`6.83 ETB` credit)** | **`~$0.30–$0.40` eq.** |

- **Consent & Safety Gate:** All depicted characters and voices are 100% stylized/synthetic; zero real person's face, likeness, photograph, or voice recording was used. API secrets live exclusively in gitignored `.env`, redacted by `sanitize_params()`, and every cut ends with a 3.0s AI disclosure card.

---

## 7. What I Would Build Next
1. **Isolated Krar Prompt & Dedicated A100/ZeroGPU Pass for Shots `02` & `06`:** Re-run `ACE-Step 1.5` without `"guitar"` or `"D minor"` so pure Ethiopian *krar* dominates, and generate subtle handwritten-page/ring-code hero motion on `shots 02` and `06`.
2. **Multi-Language Flag (`--lang am | om | ti`):** Route each Ethiopian language dynamically to its empirically strongest TTS provider (`gemini` for `am`, `addis_ai` for `om`) from a single translated storyboard contract.
3. **Interactive Story Generator UI:** Wrap `pipeline/run.py` behind a minimal web form where families input a 5-sentence memory and export a `9:16` / `16:9` short automatically.
