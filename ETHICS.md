# Ethics, Consent, Licensing & Disclosure (`ETHICS.md`)

## 1. Consent Record for Likeness and Voice (Zero-Tolerance Gate)

| Subject | Depiction Type | Real Living Person? | Consent Status | Recorded Scope & Safeguard |
|---|---|---|---|---|
| **Narrator (Young Son / Student)** | Stylized painterly character + synthetic AI voice (`Addis Voices 2` / `Gemini TTS`) | **No** (fictionalized composite character) | N/A — Non-real character | Prompted purely with descriptive visual traits (warm hand-painted storybook style, curly hair, denim/cotton jacket); **no photo or voice recording of any living individual** was uploaded or cloned. |
| **Mother** | Stylized painterly character + synthetic AI voice | **No** (archetypal fictional mother character) | N/A — Non-real character | Generated purely from text description + locked synthetic reference sheet; **no living person's likeness or voice sample** used. |
| **Aunt / Background Figures** | Stylized illustration only | **No** | N/A — Non-real character | Brief comedic silhouette/illustration; non-identifiable. |
| **User Test Reviewers (Test 1 & Test 2)** | Anonymous written feedback notes (initials/role only) | Yes (reviewers only, not depicted) | Verbal/written test participation consent | No reviewer face, voice, or personal PII appears in the film, prompts, or repository. |

> **Explicit Confirmation:** Neither the video, keyframes, nor narration replicate or clone any real living person's face, photograph, or voice. No living artist's name is used in visual style prompts (descriptive qualities only: *warm hand-painted gouache & Ethiopian sunlit film grain*).

---

## 2. Model & Tool Licenses

| Stage | Model / Tool | Provider / Source | License / Usage Terms | Notes |
|---|---|---|---|---|
| Script & Translation | `gemini-3.8-flash` / `gemini-3.7-flash` | Google AI Studio (Gemini API) | Google Generative AI API Terms (Free Tier) | Outputs usable in project; avoid sending sensitive PII to free endpoints. |
| Narration (Primary/Compare) | `Addis Voices 2` (`addisai`) | Addis AI (`api.addisassistant.com`) | Commercial API Terms (Prepaid/Trial Credit) | Purpose-built Ethiopian voices (`am-yohanes-calm`, `am-meron`, etc.). |
| Narration (Baseline/Compare) | `gemini-3.8-flash-tts` | Google AI Studio (`v1beta`) | Google Generative AI API Terms (Free Tier) | Synthesizes Amharic (`am-ET`) and baseline probes; no real-person voice cloning used. |
| Keyframes & Character Sheet | `FLUX.2 [klein] 4B` (`@cf/black-forest-labs/flux-2-klein-4b`) | Black Forest Labs on Cloudflare Workers AI | **Apache 2.0** (4B model) | 4B variant is permissively licensed (unlike 9B non-commercial); Cloudflare free tier 10,000 Neurons/day. |
| Keyframes (Fallback) | `FLUX.1 [schnell]` (`@cf/black-forest-labs/flux-1-schnell`) | Black Forest Labs on Cloudflare Workers AI | **Apache 2.0** | Fast 4-step distilled fallback. |
| Moving Shots (Hero Clips) | `Wan 2.2 TI2V-5B` | Alibaba Wan-Video (Hugging Face / Kaggle) | **Apache 2.0** | Open weights run on Kaggle 2x T4 / Colab. |
| Original Score | `ACE-Step 1.5` | ACE-Step (MIT) via Kaggle / Colab | **MIT License** | Trained on licensed, royalty-free & synthetic data; outputs commercially usable. |
| Assembly, Ducking, Subtitles, Ken Burns | `FFmpeg 9.0.2` (`imageio-ffmpeg`) & `Pillow` | Gyan.dev / LGPL-GPL / HPND | Open-source tools | Deterministic local post-production; zero external data leakage. |

---

## 3. AI Labelling, Provenance & Privacy Plan
1. **End Card Disclosure:** Every exported cut (`9:16` and `16:9`) concludes with a **3.0-second visible end card** titled `"One Ring | አንድ ጥሪ"`, stating `"Narration: Gemini TTS & Addis AI / Visuals: FLUX.2 & Wan 2.2 | Score: ACE-Step 1.5"` and `"Directed & Orchestrated by Olyad Temesgen"`.
2. **Platform Disclosure:** When publishing on YouTube / TikTok / Instagram / LinkedIn, the platform's **AI-generated / altered content toggle** will be switched ON, and the post text explicitly credits the AI workflow.
3. **Provenance & Secrets Hygiene:** No SynthID/metadata stripping filters are forced unnecessarily; `.env` credentials are strictly excluded via `.gitignore` and redacted in `runs.jsonl`.
