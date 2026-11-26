# Failure & Troubleshooting Journal (`FAILURES.md`)

Every real failure encountered while building *One Ring* (`አንድ ጥሪ`), how it was diagnosed, and what resolved or worked around it.

---

### 1. Gemini Text Models `503 UNAVAILABLE` and Retired `gemini-2.5-flash` (`404 NOT_FOUND`)
- **Where:** `pipeline/script.py` (`translate_lines_with_gemini` during Afaan Oromo ceiling probe).
- **Symptom:** `gemini-3.8-flash` (2 attempts), `gemini-3.7-flash` (2 attempts, up to `51.4s`), `gemini-3.6-flash`, and `gemini-3.5-flash` all returned `503 UNAVAILABLE` under peak demand; `gemini-2.5-flash` returned `404 NOT_FOUND` (`"This model models/gemini-2.5-flash is no longer available to new users"`).
- **Root Cause:** Free-tier model availability fluctuates under demand, and older model IDs referenced in static guides were retired.
- **Fix / Workaround:** Replaced the narrow 3-model chain with a 7-model fallback chain (`gemini-3.8-flash` -> `3.7-flash` -> `3.6-flash` -> `3.5-flash` -> `3.5-flash-lite` -> `gemini-flash-latest` -> `gemma-4-31b-it`), logging every error to `runs.jsonl`. `gemini-3.5-flash-lite` succeeded in **`3,134.8 ms`**.

---

### 2. Gemini TTS Transient Capacity Limits During Batch Narration
- **Where:** `pipeline/narration.py` (`shots 05, 09, 10` during full Amharic pass).
- **Symptom:** `gemini-3.8-flash-tts` succeeded on 7 shots (`4.9s–24.6s`), then throttled/errored on shots `05`, `09`, and `10`.
- **Root Cause:** Strict free-tier RPM/demand ceilings on `gemini-3.8-flash-tts`.
- **Fix / Workaround:** Added bounded exponential backoff retries + automatic fallback to **`gemini-3.8-flash-lite-tts`** (which completed shots `05`, `09`, `10` at `$0.00`) plus cross-provider fallback to **Addis AI** (`Addis Voices 2`).

---

### 3. Afaan Oromo (`om`) Cross-Language Pacing Stretch in Gemini TTS
- **Where:** `pipeline/benchmark_tts.py` (`outputs/benchmarks/tts_benchmark.json`, `shot_04` in `om-ET`).
- **Symptom:** On the exact same translated Afaan Oromo line, `Addis AI` (`om-bikila`) produced `8.73s` of audio, whereas `gemini-3.8-flash-tts` (`om-ET`) produced `12.95s` (+48% duration).
- **Root Cause:** General multilingual TTS engines slow down or hesitate over Qubee Afaan Oromo gemination/digraphs (`dh`, `ny`, `'` glottal stops), whereas Addis AI is trained natively on Ethiopian phonemes.
- **Fix / Workaround:** Documented as evidence for *Raising the Ceiling*: use Addis AI (`om`, `ti`, `sid`, `wal`) whenever targeting non-Amharic Ethiopian languages where native prosody matters, and use measured WAV durations (`compute_timeline`) rather than fixed shot lengths.

---

### 4. Keyframe Visual Artifacts (Age Drift, Wired Lamp-Phone, Floating Cup Physics)
- **Where:** `outputs/keyframes/shot_01.png`, `shot_03.png`, `shot_10.png` (caught during manual visual inspection).
- **Symptom:**
  1. `shot_01` rendered the 22-year-old student as a ~12-year-old boy despite referencing `son.png`.
  2. `shot_03` attached a coiled landline handset directly to the desk lamp and added garbled wall posters.
  3. `shot_10` first fused a tiny white cup floating off the side of the clay *jebena*, and on retry (`seed 1112`) hallucinated a dark coffee stream falling from mid-air into the pot.
- **Root Cause:** Mid-air pouring physics and ambiguous "phone" / "son" phrasing trigger diffusion priors (child son, corded desk phone, floating liquid).
- **Fix / Workaround:** Explicitly specified *"tall 22-year-old university student son (same adult face and height as image_1)"* in `shot_01`, *"cordless black keypad mobile phone, plain plaster wall"* in `shot_03`, and replaced mid-air pouring with *"holding a warm white finjal cup of steaming coffee while the clay jebena rests cleanly on a woven tray"* in `shot_10`. Hash caching invalidated **only those shots** (`cached=7..9`).

---

### 5. Stale Cache Bug After Filter Code Edit (`pipeline/shots.py`)
- **Where:** `pipeline/shots.py` when updating `16:9` crop/zoompan framing.
- **Symptom:** Re-running `python -m pipeline.run --mode full` printed `[shots] regenerated=0 cached=20`, keeping the old tightly cropped `16:9` videos even though `shots.py` had changed.
- **Root Cause:** `compute_input_hash()` hashed `storyboard.json` parameters and input PNG bytes, not the FFmpeg filter logic version.
- **Fix / Workaround:** Added `"renderer_version": "v2_headroom_22"` into the shot cache key so filter/crop upgrades deterministically invalidate stale renders.

---

### 6. `1:1 -> 16:9` Center-Crop Headroom Clipping & End Card Orphan Wrap
- **Where:** `outputs/film_16x9.mp4` (`shot_10` preview) and `outputs/film_9x16.mp4` (End Card preview).
- **Symptom:** Center vertical cropping (`y=0.50`) of `1024x1024` portrait frames into `1920x1080` sliced off Mother's eyes and forehead; End Card wrapped `"1.5"` onto an orphan line and repeated `"Made with AI"`.
- **Root Cause:** Portrait faces sit in the upper third of `1:1` compositions, and long single-line strings wrapped right before `"1.5"`.
- **Fix / Workaround:** Set `y_bias = 0.22` for horizontal (`width > height`) aspect crops, capped `zoompan` peak zoom to `1.08` anchored at `y=0.35`, and split `disclosure_text` cleanly across two balanced lines without duplicating the gold header.

---

### 7. Google Colab T4 `ACE-Step-1.5` Build & API Failures + Idle Disconnect
- **Where:** `notebooks/colab_t4_heritage_gpu.ipynb` (Colab T4 session).
- **Symptoms:**
  1. `ERROR: Failed to build 'flash-attn' when getting requirements to build wheel` (T4 Turing GPU lacks FlashAttention-2 and pip OOM-fails compiling CUDA kernels).
  2. `ERROR: Package 'ace-step' requires a different Python: 3.13.16 not in '<3.13,>=3.11'` (Colab default runtime upgraded to Python 3.13).
  3. `TypeError: GenerationParams.__init__() got an unexpected keyword argument 'key'` (`key` was renamed to `keyscale` in ACE-Step v1.5.1+, and batch seeds moved to `GenerationConfig.seeds`).
  4. Idle T4 runtime disconnect (`"tensor disconnected"`) mid-session.
- **Fix / Workaround:** Stripped `flash-attn` lines from `requirements*.txt` and `pyproject.toml`, installed editables with `--no-deps --ignore-requires-python` (reusing Colab's preinstalled CUDA PyTorch + PyTorch SDPA `backend='pt'`), dynamically filtered `GenerationParams` fields against `dataclasses.fields(...)` with `keyscale='D minor'`, and kept local procedural *Tizita* + Ken Burns fallbacks so the local repo always compiles cleanly.

---

### 8. Missing System `ffmpeg`, `make`, and `node` on Windows Host
- **Where:** Phase 1 Environment Preflight on Windows `PowerShell 5.1`.
- **Symptom:** `ffmpeg`, `ffprobe`, `make`, and `node` (Remotion) were absent from PATH.
- **Fix / Workaround:** Bundled `imageio-ffmpeg==0.8.1` (`ffmpeg 9.0.2-essentials` with `libx264`, `libass`, `sidechaincompress`, `loudnorm`, `zoompan`) inside `.venv`, replaced Remotion end-card rendering with deterministic Pillow + FFmpeg PNG-to-video, and added cross-platform `run.ps1` alongside `Makefile`.

---

### 9. ACE-Step 1.5 Timbre Drift Toward Western Classical Guitar
- **Where:** `outputs/music/cand_01.wav`–`cand_03.wav` generated on Colab T4.
- **Symptom:** Prompting `"warm Ethiopian acoustic krar and gentle nylon guitar underscore, subtle nostalgic tizita pentatonic melody"` in `D minor` at `78 BPM` produced 3 tracks sounding like clean Western classical acoustic guitar rather than traditional Ethiopian *krar* lyre.
- **Root Cause:** Western classical guitar/chamber music dominates licensed music datasets, so pairing `"nylon guitar"` and `"D minor"` overpowered the low-resource `"krar"` and `"tizita"` keywords.
- **Fix / Workaround:** Audited all 3 candidates under the Amharic narration; retained `cand_01.wav` as a warm, clean underscore that leaves vocal frequencies unobstructed, and documented prompt isolation (removing `"guitar"` and key signatures) as the fix for future traditional instrumentation prompts.

---

### 10. Colab `Wan2.2-TI2V-5B-Diffusers` Dependency Conflicts (`transformers 5.x` & Dirty `diffusers`)
- **Where:** `notebooks/colab_t4_heritage_gpu.ipynb` Section B after running Section A (`ACE-Step-1.5`) in the same Colab runtime.
- **Symptoms:**
  1. `FileNotFoundError` during `files.upload()` after `rm -rf /content/ACE-Step-1.5` deleted Python's active `cwd`.
  2. `ImportError: cannot import name 'divide_to_patches' from 'transformers.image_transforms'` and `cannot import name 'get_max_height_width' from 'transformers.image_utils'` caused by `pip -U transformers` pulling `transformers 5.x`.
  3. `ImportError: cannot import name 'FLASHPACK_WEIGHTS_NAME' from 'diffusers.utils'` caused by `ACE-Step-1.5` leaving a half-overwritten `diffusers` installation on disk.
- **Fix / Workaround:** Switched `cwd` to `/content` before deleting Section A directories, ran `pip uninstall -y diffusers && pip install --no-cache-dir -U diffusers ... "transformers>=4.49,<5.0"`, restarted the Colab session, and resized `1024x1024` keyframes to `576x576` (square 1:1, divisible by Wan's `32` spatial patch multiplier) with `enable_sequential_cpu_offload()` and `vae.enable_tiling()`.

---

### 11. Colab Free T4 System RAM OOM Loading `Wan2.2-TI2V-5B-Diffusers` (`12.7 GB` Ceiling)
- **Where:** Colab free T4 runtime during `WanImageToVideoPipeline.from_pretrained('Wan-AI/Wan2.2-TI2V-5B-Diffusers')`.
- **Symptom:** After downloading all 20 model files (`34.2 GB`) and reaching `Loading checkpoint shards: 5/5` (`20%` pipeline components), the Colab session repeatedly crashed and disconnected before inference began.
- **Root Cause:** Free Google Colab T4 VMs only provide `~12.7 GB` of CPU system RAM, while simultaneously instantiating the `5B` diffusion transformer and `UMT5-XXL` (`~20+ GB` combined) triggers the Linux OOM-killer before `enable_sequential_cpu_offload()` can run.
- **Fix / Workaround:** Pivoted away from local Colab T4 weight loading for Wan 2.2 to Hugging Face ZeroGPU (`prithivMLmods/Wan2.2-Fast`), generating `shot_01.mp4` and `shot_10.mp4` (`640x640`, `3.56s`) cleanly while keeping FFmpeg Ken Burns fallback for remaining shots.

---

### 12. Short `3.56s` Wan 2.2 Clip Freeze & Windows Double Extension (`.mp4.mp4`)
- **Where:** `outputs/wan_clips/` and `pipeline/shots.py` (`_adapt_wan22_clip`).
- **Symptoms:**
  1. Downloaded browser files saved with hidden Windows extensions (`shot_01.mp4.mp4`), initially bypassing `shot_01.mp4` matching.
  2. Raw Wan 2.2 clips were `3.56s` (`16 fps`), whereas `shot_01` required `6.5s` and `shot_10` required `9.5s`—naive last-frame cloning (`tpad`) would freeze Mother still for nearly `6s` on the punchline.
- **Fix / Workaround:** Normalized filenames, added `get_video_duration()` in `pipeline/ffmpeg_utils.py`, and upgraded `_adapt_wan22_clip` to apply gentle slow-motion (`setpts`) for `<=1.95x` ratios (`shot_01`) and a `1.35x` forward-reverse palindrome (`shot_10`) so Mother glances down at her coffee cup and smoothly raises her eyes back into a knowing smile on the punchline.
