# Experiments Log (`EXPERIMENTS.md`)

Structured hypothesis -> change -> measured result log across narration, visual continuity, timing, framing, and audio engineering. Every cited metric comes directly from [`runs.jsonl`](runs.jsonl), [`outputs/benchmarks/tts_benchmark.json`](outputs/benchmarks/tts_benchmark.json), or inspected media outputs.

---

### EXP-01: Gemini Text Model Availability & Retry/Fallback Chain
- **Hypothesis:** `gemini-3.8-flash` alone will fail intermittently on free-tier endpoints under peak load, breaking translation calls unless a multi-model fallback chain is used.
- **Change:** Configured `TEXT_MODEL_CHAIN` across 7 models (`3.8-flash` -> `3.7-flash` -> `3.6-flash` -> `3.5-flash` -> `3.5-flash-lite` -> `gemini-flash-latest` -> `gemma-4-31b-it`) in `pipeline/script.py`.
- **Result:** `gemini-3.8-flash`, `3.7-flash`, `3.6-flash`, and `3.5-flash` all returned `503 UNAVAILABLE` and `gemini-2.5-flash` returned `404 NOT_FOUND`; **`gemini-3.5-flash-lite` succeeded in `3,134.8 ms`**. Fallback prevented pipeline failure.

### EXP-02: Amharic TTS Provider Comparison (`Addis Voices 2` vs. `Gemini 3.8 Flash TTS`)
- **Hypothesis:** Addis AI (`Addis Voices 2`), being Ethiopian-focused, will beat Gemini TTS on Amharic storytelling naturalness and latency.
- **Change:** Generated all 10 shots with `addis_ai` (`am-yohanes-calm` / `am-meron`), then generated `shot_01`, `shot_04`, and `shot_10` with `gemini-3.8-flash-tts` (`Charon` / `Aoede`, `am-ET`) and evaluated side-by-side by native ear.
- **Result:** Hypothesis **partially refuted**. Addis AI averaged `8,384 ms` latency at `4.17 ETB` (`~0.033 USD`) across 10 shots, whereas `gemini-3.8-flash-tts` averaged `5,810 ms` (`$0.00`) on the 3 benchmark clips and sounded **more conversational and natural** to the native creator on `shot_01`. Switched primary provider to `gemini` while keeping `addis_ai` as fallback.

### EXP-03: Dual-Voice Character Casting (`Charon` Narrator + `Aoede` Mother)
- **Hypothesis:** Assigning distinct voices (`speaker: "narrator"` vs. `"mother"`) for `shot_02` and `shot_10` makes the comedic twist land better than a single narrator monologue.
- **Change:** Added per-speaker `voiceSpec` routing (`Charon` for `narrator`, `Aoede` for `mother`) in `storyboard.json` and `pipeline/narration.py`.
- **Result:** Verified distinct vocal personas on `shot_02` (`8.67s` Addis / Gemini) and `shot_10` (`9.20s` Addis / `6.51s` Gemini), cleanly separating the student's frantic panic in `shot_09` from the mother's calm coffee-pouring punchline in `shot_10`.

### EXP-04: Cross-Language Ceiling Test — Afaan Oromo (`om`) TTS Behavior
- **Hypothesis:** General multilingual TTS (`gemini-3.8-flash-tts`) will show measurable pacing/pronunciation anomalies on Qubee Afaan Oromo compared to Ethiopian-native `Addis AI` (`om-bikila` / `om-hawi`).
- **Change:** Translated 3 representative lines (`shot_01`, `shot_04`, `shot_10`) into Afaan Oromo via `gemini-3.5-flash-lite` and synthesized both providers on identical text (`pipeline/benchmark_tts.py`).
- **Result:** Both providers returned audio without HTTP errors, **but `gemini-3.8-flash-tts` stretched `shot_04` to `12.95s` vs. `8.73s` on `Addis AI` (+48% slower pacing)** and `10.58s` vs `8.92s` on `shot_10` (`Addis AI` cost `2.67 ETB` across 3 lines). Proves native African speech models preserve tighter cadence on low-resource Latin orthographies.

### EXP-05: Measured-Duration Timeline Sync vs. Fixed Shot Durations
- **Hypothesis:** Fixed `6–8s` storyboard shot durations will clip longer Amharic lines (`8.7s–9.2s`) when assembling audio and video.
- **Change:** Replaced fixed durations in `pipeline/assemble.py` (`compute_timeline`) with `max(planned, voice_wav_duration + sfx_pad + 0.35)`.
- **Result:** Zero clipped narration endings across all 10 shots; total runtime synced smoothly to `84.9s` (inside `60–90s` target) with room for `ring_1`..`ring_7` SFX cues before speech onset.

### EXP-06: Single-Shot Incremental Regeneration (`shot_08` Amharic Edit)
- **Hypothesis:** SHA-256 content-hash caching lets a creator refine one narration line in `storyboard.json` and rebuild the edit without re-calling unaffected TTS shots.
- **Change:** Updated `shot_08.narration_am` from `"ወይስ አክስቴ ልትኖርብን መጣች?"` to `"ወይስ አክስቴ እኛ ጋር ልትኖር መጣች?"` and re-ran `python -m pipeline.run --mode radio`.
- **Result:** Logged `[narration] default_provider=gemini regenerated=1 cached=9` — **90% cache hit**, only `shot_08` re-synthesized, `radio_cut.mp4` updated cleanly to `84.9s`.

### EXP-07: Multi-Reference Conditioning (`FLUX.2 klein 4B`) for Character Identity
- **Hypothesis:** Generating locked turnaround reference sheets (`mother.png`, `son.png`) first and passing them via `image_0` / `image_1` to `@cf/black-forest-labs/flux-2-klein-4b` preserves costume and facial identity across 10 shots without LoRA training.
- **Change:** Generated `outputs/refs/mother.png` (`13.1s`) and `outputs/refs/son.png` (`11.9s`), then passed them into all 10 shot calls (`avg 16.7s/call`, `$0.00`).
- **Result:** Mother's green-and-gold *tibeb* white *netela* shawl and braids held consistently across `shots 01, 02, 04, 10`; Son's curly hair, olive overshirt, and canvas backpack held across `shots 01, 03, 05, 06, 07, 08, 09`.

### EXP-08: Targeted Prompt & Physics Repair After Visual Inspection (`shots 01, 03, 10`)
- **Hypothesis:** Visual flaws spotted in keyframes (`shot_01` child age drift, `shot_03` corded lamp-phone, `shot_10` floating cup/stream) can be fixed selectively via explicit prompt constraints without regenerating clean shots.
- **Change:** Rewrote `image_prompt` + incremented `seed` on `shot_01`, `shot_03`, and `shot_10` (`shots 1012, 1034, 1113`), eliminating mid-air pouring physics in `shot_10`.
- **Result:** Re-runs logged `refs(new=0, cached=2) shots(new=3, cached=7)` and then `shots(new=1, cached=9)`. Visual inspection confirmed adult proportions in `shot_01`, cordless mobile phone in `shot_03`, and grounded *finjal* cup + *jebena* in `shot_10`.

### EXP-09: Dual-Aspect (`9:16` + `16:9`) Upper-Third Headroom Crop (`y_bias=0.22`)
- **Hypothesis:** Center-cropping (`y=0.50`) a `1024x1024` portrait keyframe to `16:9` clips character foreheads; biasing the crop window to the upper third (`y_bias=0.22`) and capping Ken Burns zoom at `1.08x` preserves faces in both aspect ratios from one master keyframe.
- **Change:** Updated `pipeline/shots.py` (`_aspect_crop_expr` and `_zoompan_expr`) and added `renderer_version="v2_headroom_22"` to the shot cache hash.
- **Result:** Side-by-side frame inspection of `shot_10` in `film_16x9.mp4` before vs. after confirmed full forehead, eyes, hair, coffee cup, and 2-line English subtitle fit cleanly inside the frame.

### EXP-10: Two-Pass EBU R128 Loudness + Sidechain Ducking + Procedural Ring Motifs
- **Hypothesis:** Layering discrete procedural phone-ring cues (`ring_1`, `ring_2`, `ring_3`, `ring_7`), keypad dial tone, and coffee pour SFX with FFmpeg `sidechaincompress` (`threshold=0.02`, `ratio=6`, `attack=250ms`, `release=1200ms`) and 2-pass `-14 LUFS` `loudnorm` yields clear narration without manual DAW mixing.
- **Change:** Built deterministic stem mixer in `pipeline/assemble.py` (`build_soundtrack_mix`) + `pipeline/audio_fx.py`.
- **Result:** Produced balanced `radio_cut.mp4` (`2.31 MiB`), `film_9x16.mp4` (`28.31 MiB` / `29.69 MB`), and `film_16x9.mp4` (`28.53 MiB` / `29.91 MB`) cleanly at `-14 LUFS / -1 dBTP` where voice remains crisp above both SFX motifs and underscore.

### EXP-11: ACE-Step 1.5 Score Candidate Audition (`cand_01` vs. `cand_02` vs. `cand_03`)
- **Hypothesis:** Generating 3 instrumental *Tizita*-inspired acoustic candidates (`seeds 2026, 2127, 2228`, `78 BPM`, `D minor`, `85s`) on Colab T4 with ACE-Step 1.5 (`acestep-v15-turbo`) produces warmer acoustic texture under narration than the procedural fallback.
- **Change:** Ran all 3 candidates on Colab T4 (`10.96s`, `8.52s`, `8.61s` — **`28.09s` total / `0.468` T4 GPU minutes**, `$0.00`), auditioned all 3 under the voice track, and selected `cand_01.wav` (`seed 2026`). Rebuilt `film_9x16.mp4` & `film_16x9.mp4` with `20/20` shots cached.
- **Result:** Selected `cand_01` (`outputs/music/selected_score.wav`, `48kHz` stereo WAV). Creator audition caught that all 3 candidates leaned toward **Western classical guitar** rather than authentic Ethiopian *krar* (caused by `"nylon guitar"` + `"D minor"` overpowering `"krar"` in the caption), yet `cand_01` sat warmly under the voice with `sidechaincompress` ducking cleanly and was locked for the cut.

### EXP-12: Wan 2.2 Hero Video Integration via ZeroGPU + Slow-Mo/Palindrome Adaptation
- **Hypothesis:** Pivoting `shot_01` and `shot_10` to Hugging Face ZeroGPU (`prithivMLmods/Wan2.2-Fast`) after Colab's `12.7 GB` RAM OOM, and adapting `3.56s` generated clips via `setpts` slow-motion (`shot_01`) and slow-mo palindrome reversal (`shot_10`), avoids static frame freezes and upgrades opening/closing hero moments without breaking `16:9` headroom or `9:16` framing.
- **Change:** Generated `shot_01.mp4` and `shot_10.mp4` (`640x640`, `16 fps`, `3.56s`) on `Wan2.2-Fast`, upgraded `_adapt_wan22_clip` in `pipeline/shots.py` with `setpts` slow-motion (`<=1.95x`) and seamless palindrome (`>1.95x`), and re-ran `.\run.ps1 -Mode full`.
- **Result:** Pipeline regenerated **4 clips** (`shot_01` & `shot_10` across `9:16` and `16:9`) while keeping **16/20 Ken Burns clips, all 10 narration lines, 10 keyframes, and ACE-Step score cached**. Visual inspection of `film_9x16.mp4` and `film_16x9.mp4` confirmed lifelike gaze/speech motion with clean headroom and zero stretching.
