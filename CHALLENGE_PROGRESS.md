# Heritage Short — Challenge Progress & ADRs (`CHALLENGE_PROGRESS.md`)

**Challenge:** AI-Content Generation: The Heritage Short (`One Ring` / `አንድ ጥሪ`)  
**Mode:** Guided Co-Build (`MASTER_WORKFLOW.md`)  
**Deadline:** Thursday, 26 November 2026, 23:59 EAT  
**Primary Language:** Amharic (`am`), English burned-in subtitles  
**Ceiling Track:** Gemini TTS vs. Addis AI (`Addis Voices 2`) Amharic benchmark + Afaan Oromo (`om`) cross-language failure/pronunciation study

---

## Architecture Decision Records (ADRs)

- **ADR-001 (Dual TTS Providers behind Single Contract):** Support both `addis_ai` (`Addis Voices 2`) and `gemini` (`gemini-3.8-flash-tts`) via `pipeline/narration.py` rather than hardcoding Gemini TTS only. *Rejected:* Gemini-only TTS. *Trade-off:* Slightly more adapter code, but eliminates single-provider pronunciation risk on Amharic/Oromo and generates empirical benchmark evidence for `EXPERIMENTS.md` and `COSTS.md`.
- **ADR-002 (Hybrid Motion Stage `wan22` + `ken_burns`):** Allow each shot in `storyboard.json` to specify `"motion_backend": "wan22" | "ken_burns"` with automatic fallback to varied FFmpeg `zoompan` motion when a Wan 2.2 clip is absent or fails. *Rejected:* All-or-nothing Wan 2.2 dependency. *Trade-off:* Guarantees an end-to-end 60–90s film within today's deadline while showcasing Wan 2.2 TI2V-5B hero clips.
- **ADR-003 (Bundled `imageio-ffmpeg` + Deterministic Procedural SFX):** Use `imageio-ffmpeg` (`ffmpeg 9.0.2`) for local assembly instead of requiring system-wide `ffmpeg` or Node/Remotion. *Rejected:* External Node/Remotion build chain. *Trade-off:* Zero Node dependency on clean Windows/Linux clones while still producing crisp titles, safe-area `.ass` subtitles, sidechain ducking, `-14 LUFS` loudness, and synthesized phone-ring/coffee-pour motifs.
- **ADR-004 (Content-Hash Caching + Strict `runs.jsonl`):** Cache every stage output by SHA-256 of canonical inputs + upstream input file digests in `outputs/.cache/` and log every actual model call to `runs.jsonl`. *Rejected:* Timestamp-only caching. *Trade-off:* Editing one prompt or narration line deterministically invalidates only that single shot (and downstream assembly) for clean live walkthrough verification.

---

## Milestone Tracker
- **M1:** Contract, schema, cache, telemetry, `DESIGN.md`, `ETHICS.md`, unit tests — **Complete** (`tests/test_core.py`)
- **M2:** `storyboard.json`, `script.py`, `narration.py` (Gemini + Addis AI), `assemble.py --mode radio` (`outputs/radio_cut.mp4`), TTS Amharic + Afaan Oromo benchmark — **Complete** (`User Test 1` awaiting >=3 external listener notes in `DESIGN.md`)
- **M3:** `keyframes.py` (Cloudflare FLUX.2 klein 4B, 2 refs + 10 conditioned keyframes, visual repair of shots 01/03/10), `music.py` (Colab T4 ACE-Step 1.5 `cand_01`–`cand_03`, `0.468` GPU min), `shots.py` (hybrid `Wan2.2-Fast` ZeroGPU clips for `shot_01` & `shot_10` with slow-mo/palindrome + FFmpeg Ken Burns with `y_bias=0.22` headroom) — **Complete**
- **M4:** Full `9:16` & `16:9` MP4 exports (`84.9s` each, Wan 2.2 hero shots + ACE-Step 1.5 + Gemini TTS) — **Complete** (`User Test 2` awaiting >=3 external listener notes in `DESIGN.md`)
- **M5:** `ARCHITECTURE.md`, `FAILURES.md`, `EXPERIMENTS.md`, `COSTS.md`, `README.md`, `REPORT.md`, `WALKTHROUGH_GUIDE.md`, `Makefile`, `run.ps1`, `pipeline/report_metrics.py` — **Complete (Pending user's final audience test notes, walkthrough recording, GitHub push, public post, and Tenx submission)**
