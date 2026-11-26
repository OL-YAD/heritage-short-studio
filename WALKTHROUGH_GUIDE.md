# Walkthrough Video & Public Post Guide (`WALKTHROUGH_GUIDE.md`)

## 1. Walkthrough Video Checklist (Max 5 Minutes, 30 pts)

Keep your screen recording **3:30–4:30** so it never exceeds 5 minutes:

1. **0:00–0:45 — The Story & Pipeline Overview:**
   - Open [`README.md`](README.md) and [`storyboard.json`](storyboard.json).
   - Explain: *"One Ring (`አንድ ጥሪ`) is an 85s Amharic film built from one validated contract (`storyboard.json` + `schema/storyboard.schema.json`) driving 6 modular stages: `script`, `narration`, `keyframes`, `music`, `shots`, and `assemble` (`9:16` + `16:9`)."*

2. **0:45–1:45 — Architecture, Hashing & One Hard Engineering Decision:**
   - Show [`ARCHITECTURE.md`](ARCHITECTURE.md) or `pipeline/cache.py` + `pipeline/shots.py`.
   - Explain one hard decision: *"When I generated `16:9` from `1024x1024` keyframes, center-cropping sliced Mother's forehead off in `shot_10`. Fixing `y_bias=0.22` in `shots.py` initially hit a stale cache (`cached=20`) because the hash only watched `storyboard.json`—so I added `renderer_version` to the cache hash (`pipeline/shots.py`) and also caught/fixed floating-cup physics in `shot_10` via visual inspection."*

3. **1:45–3:30 — LIVE Single-Shot Regeneration (Required Proof!):**
   - Show `runs.jsonl` line count before running:
     ```powershell
     (Get-Content runs.jsonl).Count
     ```
   - Open `storyboard.json` on screen and edit **ONE** narration line or **ONE** keyframe prompt (e.g., tweak a word in `shot_07.narration_am`, or tweak `shot_05.image_prompt` + increment its `seed`).
   - Run the pipeline live:
     ```powershell
     .\run.ps1 -Mode full
     ```
   - *(You may pause recording briefly while FFmpeg finishes assembling, then resume and show the terminal output + last lines of `runs.jsonl`!)*
   - Point directly to the terminal proof: **`regenerated=1 cached=9`** and show **`runs.jsonl` added ONLY ONE new model call**!

4. **3:30–4:15 — Costs, Failures & Audience Takeaways:**
   - Briefly show `outputs/film_9x16.mp4` playing (3–5s preview) + [`COSTS.md`](COSTS.md) (`$0.00` cash, `6.83 ETB` free signup credit, `0.47` T4 GPU min).

> **Remember:** After recording your live demo, revert any temporary demo edit (or keep a clean final commit) so your repo stays clean and tested!

---

## 2. Public Post Draft (20 pts — Switch Platform AI Label ON!)

Feel free to adapt this in your own voice for LinkedIn / X / YouTube / TikTok:

> When you leave home in Ethiopia, your mother doesn't always tell you to call—because airtime costs money. She tells you: *"Just give me one ring so I know you're alive."*
>
> I turned that memory (*One Ring* / *አንድ ጥሪ*) into an 85-second AI short film in Amharic—not by prompting clips by hand, but by building a reproducible code studio (`storyboard.json` -> schema validation -> SHA-256 cached stages -> FFmpeg ducking & `-14 LUFS` mastering) powered by free/open tools: Gemini 3.8 Flash TTS, Addis AI, Cloudflare Workers AI (`FLUX.2 klein 4B`), ACE-Step 1.5 on Colab T4, and FFmpeg.
>
> **Biggest lesson building it:** Generation is easy; engineering is everything around the call. Free-tier `503` spikes, retired model IDs, Colab Python `3.13` / `flash-attn` breaks, floating coffee cups, and stale cache keys taught me why contract validation, visual inspection before video generation, and hash-based single-shot regeneration matter more than any single model.
>
> *(Made with AI — AI disclosure enabled.)*
