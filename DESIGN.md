# Design Thinking & Audience Record (`DESIGN.md`)

## 1. Story, Audience & Intent (Defined Pre-Generation)

### Story: *One Ring* (`አንድ ጥሪ`)
A warm, funny, true-to-life Ethiopian family memory about leaving home for the city with a basic phone and one instruction from your mother: *"Don't call. Just ring. Calls cost money. One ring means you're alive."* One ring becomes nine written rules—until seven frantic rings arrive with page seven missing, forcing an anxious call back only to hear her calmly pouring coffee: *"Seven means call me. Now, since you're already paying, sit down—let me tell you about your aunt."*

### Target Audience & Personas
1. **Primary Audience:** Young Ethiopian adults, university students, and early-career professionals living away from home in Addis Ababa or abroad (watching vertically `9:16` on Telegram, TikTok, Instagram Reels, and WhatsApp family groups).
2. **Secondary Audience:** Parents and older relatives (watching together or on YouTube/WhatsApp horizontal `16:9`) who instantly recognize missed-call ("flashing") codes as a quiet language of care.

### Core Intent
When the 85-second film ends, the viewer should **laugh out loud with recognition, feel a sudden warmth in their chest, and send it to their mother or sibling saying "this is literally us."**

---

## 2. Shot-by-Shot Design Rationale
Every shot in `storyboard.json` carries a `reason`, `shot_size`, and `sfx_cue` selected to alternate wide context, medium human warmth, and tight object inserts (phone screen, notebook, pouring *jebena*):
- **Shots 01–02 (Leaving Home & Rule 1):** Establish the departure and the mother's practical love ("airtime is expensive, love is one ring").
- **Shot 03 (Evening Habit):** Show the peace of the single evening ring (`ring_1` motif introduced).
- **Shots 04–05 (Rules 2–9 & The Notebook):** Escalate comedic complexity via the two-ring and three-ring rules and the crowded study notebook.
- **Shots 06–08 (Seven Rings & Panic):** Break the rhythm with `ring_7`, a torn notebook page, and fast comedic disaster guesses (wedding, escaped goat, aunt moving in).
- **Shots 09–10 (The Call & The Punchline):** Pay off the tension with the call (`dial_call`) cutting cleanly into calm coffee pouring (`coffee_pour`) and the warm maternal twist.

---

## 3. User Test 1: Radio Cut Prototype (Narration + SFX + Temp Bed on Black Screen)
*Goal: Validate pacing, Amharic comedic timing, pronunciation, and emotional landing BEFORE generating images or video.*

### Pre-Test Automated & Creator Review (Completed)
- **Creator & Automated Checks:**
  - **Voice Comparison (`shot_01`, `shot_04`, `shot_10`):** Creator listened side-by-side to `Addis AI (am-yohanes-calm / am-meron)` vs `Gemini 3.8 Flash TTS (Charon / Aoede)` and selected **Gemini TTS** as more natural and conversational in Amharic (`outputs/radio_cut.mp4` rebuilt from `85.5s` to `85.2s`).
  - **Colloquial Amharic Revision (`shot_08`):** Creator edited `storyboard.json` line 230 from `"ወይስ አክስቴ ልትኖርብን መጣች?"` to `"ወይስ አክስቴ እኛ ጋር ልትኖር መጣች?"` for more natural spoken rhythm. Re-running `pipeline.run --mode radio` regenerated **1 of 10 shots (`shot_08`)**, updating runtime to `84.9s`.
  - **Deterministic Timing & Subtitle Audit:** All 10 subtitle cues stay `<= 2` lines and `<= 42` chars/line inside the `9:16` safe zone; soundtrack mastered to `-14 LUFS` with `sidechaincompress` ducking.

### External Audience Feedback (>= 3 Target Listeners — Pending Real Listener Input)
> **Integrity Note:** Only real human listener feedback is recorded here. Share `outputs/radio_cut.mp4` (`84.9s`) in Slack / family chat and fill in the 3 listener reactions below before final submission.

| Listener | Relationship / Persona | What Landed / Emotional Reaction | Requested Change | Storyboard Action Taken |
|---|---|---|---|---|
| **Tester 1** | `[Pending: e.g., Sibling / Friend]` | `[Pending real reaction]` | `[Pending]` | `[Pending]` |
| **Tester 2** | `[Pending: e.g., Parent / Relative]` | `[Pending real reaction]` | `[Pending]` | `[Pending]` |
| **Tester 3** | `[Pending: e.g., Cohort Peer on Slack]` | `[Pending real reaction]` | `[Pending]` | `[Pending]` |

---

## 4. User Test 2: Near-Final Cut (`9:16` and `16:9` with Visuals, Music, Subtitles, End Card)
*Goal: Validate character continuity, English subtitle readability inside vertical safe areas, audio ducking clarity, and emotional payoff.*

- **Status:** Pending M4 near-final assembly and >= 3 real listener reviews.

| Listener | Format Watched (`9:16` / `16:9`) | Visual & Continuity Feedback | Audio / Subtitle / Pacing Feedback | Final Polish Applied |
|---|---|---|---|---|
| **Tester 1** | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` |
| **Tester 2** | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` |
| **Tester 3** | `[Pending]` | `[Pending]` | `[Pending]` | `[Pending]` |
