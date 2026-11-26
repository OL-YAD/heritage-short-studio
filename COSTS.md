# Measured Costs & Latency Ledger (`COSTS.md`)

All measurements below are computed directly from [`runs.jsonl`](runs.jsonl) via `python -m pipeline.report_metrics` (**100 logged calls** in total).

---

## 1. Free-Tier Allowance Observed Live (Ethiopia, Zero Credit Card)

| Provider / Platform | Model Used | Observed Free Limit / Credit | Cost Incurred |
|---|---|---|---|
| **Google AI Studio (Gemini API)** | `gemini-3.5-flash-lite`, `gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts` | Free tier (strict RPM/RPD caps; `503` spikes under load; `gemini-2.5-flash` retired) | **$0.00** |
| **Addis AI (`Addis Voices 2`)** | `am-yohanes-calm`, `am-meron`, `om-bikila`, `om-hawi` | **Br 500.00 (500 ETB)** signup testing balance (`5 ETB / audio min`, ~100 free mins) | **6.83 ETB** (~$0.055) from free credit (**Br 493.17 remaining**) |
| **Cloudflare Workers AI** | `@cf/black-forest-labs/flux-2-klein-4b` | **10,000 Neurons / day** free (resets `00:00 UTC`), zero credit card | **$0.00** |
| **Google Colab** | Free `T4 GPU` (15 GB VRAM / `12.7 GB` RAM) | Free dynamic T4 sessions | **$0.00** (`0.468 GPU min` for 3 ACE-Step 1.5 tracks; `12.7 GB` RAM hit OOM on Wan2.2-5B) |
| **Hugging Face ZeroGPU** | `prithivMLmods/Wan2.2-Fast` | Free community ZeroGPU Space | **$0.00** (`2` hero video clips generated: `shot_01.mp4`, `shot_10.mp4`) |
| **Local CPU (`FFmpeg 9.0.2`)** | `libx264`, `zoompan`, `sidechaincompress`, `loudnorm`, `libass` | Unlimited local execution via `imageio-ffmpeg` | **$0.00** |

---

## 2. Measured Latency & Spend by Pipeline Stage (`runs.jsonl`)

| Stage | Provider & Model | Calls | Avg Latency | Total Time | Measured Cost | List-Price Equivalent |
|---|---|---:|---:|---:|---:|---|
| **Script / Translation** | Gemini (`3.8/3.7/3.6/3.5-flash` errors + `3.5-flash-lite` ok) | 8 (`7` err, `1` ok) | `3,134.8 ms` (ok) | `132.58 s` | `$0.00` | `< $0.001` (few hundred tokens) |
| **Narration (Final Film)** | Gemini `3.8-flash-tts` (`7`) + `3.8-flash-lite-tts` (`4`) | 11 | `15,687 ms` | `172.56 s` | `$0.00` | `~$0.02` list-price est. (~76s audio) |
| **Narration (Addis Benchmark)** | Addis AI `addis-voices-2` (`10` Amharic) | 10 | `8,384.0 ms` | `83.84 s` | `4.1665 ETB` (credit) | **4.17 ETB** (`5 ETB/min`, ~50s audio) |
| **TTS Cross-Lang Benchmark** | Gemini (`6` calls) + Addis AI (`3` `om` calls) | 9 | `6,747 ms` | `60.72 s` | `2.6667 ETB` (credit) | `2.67 ETB` (`~$0.02`) |
| **Character Reference Sheets** | Cloudflare `flux-2-klein-4b` (`1024x1024`) | 2 | `12,490.5 ms` | `24.98 s` | `$0.00` | `~$0.015`–`$0.03` equiv. |
| **Shot Keyframes (incl. 4 prompt/seed fixes)** | Cloudflare `flux-2-klein-4b` (`1024x1024`, conditioned) | 14 | `16,737.8 ms` | `234.33 s` | `$0.00` | `~$0.10`–`$0.21` equiv. |
| **Music Underscore (`ACE-Step 1.5`)** | Colab T4 `acestep-v15-turbo` (`10.96s`, `8.52s`, `8.61s`) + fallback (`1`) | 2 (`3` Colab) | `9,363 ms` (Colab) | `28.09 s` (`0.468 GPU min`) | `$0.00` | `~$0.002` (`~$0.25/hr` T4 eq.) |
| **Moving Shots (Wan 2.2 + Ken Burns)** | `prithivMLmods/Wan2.2-Fast` ZeroGPU (`shot_01`, `shot_10` -> `4` adapted clips) + FFmpeg `zoompan` (`40` logged runs) | 44 (`4` Wan, `40` KB) | `3,959 ms` (Wan adapt) / `6,357 ms` (KB) | `270.11 s` local CPU | `$0.00` | `$0.00` local (`~$0.05` ZeroGPU/cloud I2V eq.) |
| **Total Logged Across All Iterations** | **All Stages** | **100** | — | **`982.82 s` (`16.4 min` API/CPU) + `0.47` T4 GPU min (+2 ZeroGPU clips)** | **`6.83 ETB` free credit (`$0.00` cash)** | **`~$0.30–$0.40` total list equivalent** |

*(All API & local processing counts above reproduce directly from `runs.jsonl` via `python -m pipeline.report_metrics`.)*
