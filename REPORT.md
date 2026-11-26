# Project Report: *One Ring* (`አንድ ጥሪ`) — The Heritage Short

> **Note:** Export/upload this report as a PDF or Word document (or share via public Google Doc link) for Assignment 1. Fill in the `[Pending]` audience feedback quotes after running your >= 3 real listener checks in [`DESIGN.md`](DESIGN.md).

---

## 1. What I Set Out to Make and For Whom
I set out to build both a **60–90 second Amharic short film** (*One Ring* / *አንድ ጥሪ*) and a **single-command, schema-driven AI studio pipeline** that regenerates the film reproducibly from [`storyboard.json`](storyboard.json).

- **The Story:** A true-to-life Ethiopian family memory about leaving home for the city with one rule from your mother—*"Don't call. Just ring. Calls cost money. One ring means you're alive"*—which grows into nine notebook-tracked ring codes until seven frantic rings force an anxious call back, revealing mother calmly drinking coffee: *"Seven means call me. Now, since you're paying, sit down—let me tell you about your aunt."*
- **Target Audience:** Young Ethiopians living away from home (`9:16` vertical for Telegram, TikTok, Reels) and parents/relatives (`16:9` horizontal for YouTube/family chats).
- **Intended Impact:** Immediate laughter of recognition followed by warmth—the kind of clip you immediately forward to your mother or sibling.

---

## 2. What I Learned From My Audience (And What Changed)
*Before generating pictures or video, I prototyped the story audio-first as an `85s` black-screen Radio Cut (`outputs/radio_cut.mp4`) and tested both TTS models directly:*

1. **Voice & Colloquial Phrasing Changes:**
   - Comparing **Addis AI (`Addis Voices 2`)** vs. **Gemini `gemini-3.8-flash-tts`** side-by-side in Amharic (`shot_01`, `shot_04`, `shot_10`), Gemini sounded noticeably more conversational and natural to native ears, prompting a provider switch in `storyboard.json` (`addis_ai` retained as automatic fallback).
   - Reviewing `shot_08` led to editing `"ወይስ አክስቴ ልትኖርብን መጣች?"` to the more natural `"ወይስ አክስቴ እኛ ጋር ልትኖር መጣች?"`—demonstrating our SHA-256 cache (`regenerated=1, cached=9`).
2. **Audience Test 1 & Test 2 Summary:**
   - **Test 1 (Radio Cut, >= 3 listeners):** `[Insert exact listener reactions and storyboard changes from DESIGN.md after running Test 1]`
   - **Test 2 (Near-Final Cut, >= 3 listeners):** `[Insert exact visual/subtitle/audio feedback and final tweaks from DESIGN.md after running Test 2]`

---

## 3. The Hardest Problem and How I Solved It
Two interlocking engineering problems posed the biggest threat to reliability and visual quality:

1. **Dual-Aspect Continuity & Visual Artifacts Across 10 Shots:**
   - *Problem:* Generating 10 keyframes independently risks character drift (the student changing clothes or age between shots), physics hallucinations (a floating coffee cup and mid-air pour stream in `shot_10`, a corded lamp-phone in `shot_03`), and **forehead clipping** when center-cropping `1024x1024` portraits to `16:9` (`shot_10` eyes sliced off).
   - *Solution:* I generated two locked turnaround character sheets (`outputs/refs/mother.png`, `son.png`) first and passed them via `image_0`/`image_1` conditioning to `@cf/black-forest-labs/flux-2-klein-4b`, hashing the reference file bytes into each shot's cache key. After inspecting every frame, I fixed physics/age prompts selectively (regenerating only 3 shots, then 1 shot, while keeping 6–9 cached) and added an upper-third `y_bias=0.22` horizontal crop + `renderer_version` cache invalidation in `pipeline/shots.py`.
2. **Unreliable Free-Tier APIs, Colab `12.7 GB` RAM OOM & Short-Clip Adaptation:**
   - *Problem:* Live `gemini-3.8/3.7/3.6/3.5-flash` endpoints threw `503 UNAVAILABLE`, `gemini-2.5-flash` returned `404 NOT_FOUND` (retired), `gemini-3.8-flash-tts` throttled mid-run, Colab T4 broke `ACE-Step-1.5` (`flash-attn`, Python `3.13.16`, `key` -> `keyscale`), and `Wan2.2-TI2V-5B` crashed Colab's `12.7 GB` system RAM during shard loading (`Loading checkpoint shards: 5/5`).
   - *Solution:* Built multi-model fallback chains (`TEXT_MODEL_CHAIN` -> `gemini-3.5-flash-lite`; `3.8-flash-tts` -> `3.8-flash-lite-tts` -> `addis_ai`), patched `ACE-Step-1.5` to finish 3 score tracks in `28.09s`, pivoted hero video generation (`shot_01`, `shot_10`) to Hugging Face ZeroGPU (`prithivMLmods/Wan2.2-Fast`), and engineered slow-motion + palindrome adaptation in `pipeline/shots.py` so `3.56s` clips fill `6.5s` and `9.5s` shots without awkward freezes while keeping Ken Burns fallback for the remaining 8 shots.

---

## 4. Suggested Practices Tested Honestly

### Practice That Beat My Instinct: **Audio-First Radio Cut + Visual Inspection Before Animating**
- *Initial instinct:* Jump straight into generating images and video clips as soon as the script existed.
- *What happened:* Building the `85s` black-screen Radio Cut first forced measured WAV durations (`compute_timeline`) to dictate shot lengths—preventing clipped Amharic narration (`8.7s–9.2s` lines would have overflowed fixed `6s` clips)—and allowed editing `shot_08` and swapping TTS providers for `$0` before generating a single image. Similarly, inspecting every still keyframe before video animation caught age drift (`shot_01`), a corded lamp-phone (`shot_03`), and floating-cup physics (`shot_10`) cheaply.

### Practice That Did NOT Work as Expected: **Expecting Default Local-Culture Instrument & Language Fidelity From Prompts Alone**
- *Initial expectation:* Prompting `"Ethiopian acoustic krar ... tizita"` in ACE-Step 1.5 and assuming Addis AI would automatically beat Gemini TTS on Amharic storytelling.
- *Evidence:* Both instincts flipped under empirical testing:
  1. In `ACE-Step 1.5`, pairing `"nylon guitar"` and `"D minor"` caused all three T4 candidates (`cand_01`–`cand_03`) to sound like **Western classical acoustic guitar**, completely masking the Ethiopian *krar* prompt.
  2. On Amharic narration, native ear listening showed **Gemini `3.8-flash-tts`** sounded warmer and more natural for storytelling (`shot_01`) than Addis AI, whereas on **Afaan Oromo** (`EXP-04`), Gemini slowed down awkwardly (`12.95s` vs. Addis AI's `8.73s` on `shot_04`). Prompting and provider assumptions must always be verified by ear.

---

## 5. Raising the Ceiling: Cross-Provider & Multi-Language TTS Study (Amharic + Afaan Oromo)
Rather than locking into a single TTS API, I engineered `pipeline/narration.py` and `pipeline/benchmark_tts.py` to support **per-speaker provider routing** (`gemini` vs. `addis_ai`) and systematically benchmarked both providers across **Amharic (`am`)** and **Afaan Oromo (`om`)**:
- **Amharic (`am`):** Gemini `3.8-flash-tts` was faster (`5.81s` avg vs. `8.38s` on Addis AI across benchmarked/full calls), `$0.00` vs. `4.17 ETB`, and preferred by ear for conversational storytelling.
- **Afaan Oromo (`om`):** Translating via `gemini-3.5-flash-lite` and running both TTS models revealed a striking divergence on `shot_04`: Addis AI (`om-bikila`) delivered crisp `8.73s` audio (`1.17 ETB`), while Gemini (`om-ET`) stretched the identical line to **`12.95s`** (+48% duration).
- **Insight:** Global frontier TTS models now excel in higher-resource Ethiopian languages like Amharic, while specialist local platforms (`Addis AI`) retain a clear cadence advantage on lower-resource Latin-orthography languages like Afaan Oromo.

---

## 6. What I Would Build Next
1. **True Wan 2.2 TI2V-5B Hero Shots & Isolated Krar Audio Test:** Finish running `shots 01, 02, 06, 10` through `Wan2.2-TI2V-5B-Diffusers` on T4 (`enable_sequential_cpu_offload()`) and test an isolated `"Ethiopian krar, no guitar, no orchestra"` ACE-Step 1.5 run (`keyscale=''`).
2. **Multi-Language Batch Export (`--lang om | ti | am`):** Extend `storyboard.json` + `pipeline/script.py` so one storyboard automatically renders localized Amharic, Afaan Oromo, and Tigrinya editions routed to the best-performing TTS provider per language.
3. **Interactive Story Generator UI:** Wrap `pipeline/run.py` behind a lightweight Gradio/web form where family members can type or record a 5-sentence memory and download a finished `9:16` heritage short.
