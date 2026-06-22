# Provenance Guard

A backend system for creative sharing platforms to classify submitted text content, score confidence in that classification, surface transparency labels to readers, and handle appeals from creators who believe they've been misclassified.

**AI201 Project 4 — Applications of AI Engineering**

---

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate          # Mac/Linux
pip install -r requirements.txt

cp .env.example .env
# Add your GROQ_API_KEY to .env

python app.py
# Server runs at http://localhost:5001
# Note: macOS AirPlay uses port 5000; we use 5001 to avoid conflicts.
```

---

## Architecture Overview

When a creator submits content, the following path executes:

1. **POST /submit** receives `text`, `creator_id`, and optional `metadata` / `image_description`
2. **Rate limiter** checks the client IP (10/min, 100/day)
3. **Detection pipeline** runs four signals in parallel:
   - Groq LLM semantic classification
   - Stylometric heuristics (sentence variance, TTR, punctuation)
   - Burstiness analysis (sentence length variance)
   - Metadata heuristics (optional)
4. **Scoring engine** combines signals with documented weights and applies false-positive bias
5. **Label generator** maps confidence to one of three plain-language transparency labels
6. **SQLite storage** persists the submission and appends a structured audit log entry
7. JSON response returns `content_id`, `attribution`, `confidence`, `label`, and `signals`

If a creator disagrees, **POST /appeal** updates status to `under_review` and logs the appeal alongside the original decision.

See [planning.md](planning.md) for the full architecture diagram and design rationale.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/submit` | Classify text content |
| POST | `/appeal` | Contest a classification |
| POST | `/verify` | Request verified-human certificate |
| GET | `/log` | View audit log entries |
| GET | `/content/<id>` | Get submission details |
| GET | `/dashboard` | Analytics dashboard (HTML) |
| GET | `/api/stats` | Analytics JSON |

### Example: Submit content

```bash
curl -s -X POST http://localhost:5001/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "The sun dipped below the horizon...", "creator_id": "user-1"}' \
  | python -m json.tool
```

### Example: Appeal

```bash
curl -s -X POST http://localhost:5001/appeal \
  -H "Content-Type: application/json" \
  -d '{"content_id": "YOUR-CONTENT-ID", "creator_reasoning": "I wrote this myself."}' \
  | python -m json.tool
```

---

## Detection Signals

### Signal 1: Groq LLM (`llm_score`)

**Measures:** Semantic coherence, formulaic transitions, hedging language, and overall AI-typical prose patterns.

**Why chosen:** Captures holistic meaning and style that statistical methods miss. Uses `llama-3.3-70b-versatile` with a structured JSON prompt.

**Blind spot:** Edited AI output, non-native formal human writing, academic prose.

### Signal 2: Stylometry (`stylo_score`)

**Measures:** Sentence-length variance (coefficient of variation), type-token ratio, and punctuation density.

**Why chosen:** Pure Python, no API cost, genuinely independent from semantic analysis. AI text tends toward uniform structure.

**Blind spot:** Poetry with repetition, minimalist prose, very short texts.

### Signal 3: Burstiness (`burst_score`)

**Measures:** Variance in word-count per sentence relative to the mean.

**Why chosen:** Humans naturally mix short punchy sentences with long ones; LLMs default to medium-length uniformity.

**Blind spot:** Texts with fewer than 3 sentences (defaults to neutral 0.5).

### Signal 4: Metadata (`meta_score`) — Multi-modal

**Measures:** `revision_count`, `draft_history` length, `writing_tool`, and `source` fields from optional metadata.

**Why chosen:** Provenance metadata provides independent evidence of human drafting when present.

**Blind spot:** Spoofed metadata from bad actors.

---

## Confidence Scoring

**Combination:** Weighted ensemble — LLM 45%, Stylometry 25%, Burstiness 20%, Metadata 10%. When metadata is absent, its weight redistributes proportionally to the other three signals.

**False-positive bias:** If the LLM scores high (>0.6) but both structural signals score low (<0.4), confidence is capped at 0.65 (uncertain band). On a writing platform, falsely labeling human work as AI is worse than missing AI content.

**Thresholds:**
| Confidence | Attribution |
|------------|-------------|
| ≥ 0.72 | `likely_ai` |
| ≤ 0.38 | `likely_human` |
| 0.38 – 0.72 | `uncertain` |

**Validation:** Tested with four canonical inputs (see `tests/test_scoring.py`):
- Clearly AI text → higher stylometry and burstiness scores than clearly human text
- False-positive bias correctly caps confidence when signals disagree
- All three label variants are reachable at different score ranges

---

## Transparency Labels

Exact text displayed to readers for each variant:

### High-confidence AI (`confidence ≥ 0.72`)

> Likely AI-generated — Our analysis found strong patterns consistent with machine-written text (confidence: {pct}%). This label helps readers understand how the content was produced.

### High-confidence human (`confidence ≤ 0.38`)

> Likely human-written — Our analysis did not find significant AI-generation signals (confidence: {pct}%). Attribution appears consistent with original human authorship.

### Uncertain (`0.38 < confidence < 0.72`)

> Attribution unclear — We could not determine authorship with confidence (score: {pct}% toward AI). The creator may appeal for human review. A mistaken AI label is taken seriously.

### Verified Human badge (stretch)

> Verified Human Creator — This creator completed additional verification steps. Original authorship attested.

---

## Rate Limiting

**Limits:** `10 per minute; 100 per day` per IP on `POST /submit`.

**Reasoning:** A typical writer submits a few drafts per session — maybe 3–5 pieces in an hour. Ten per minute allows legitimate burst activity (pasting revisions, testing) while blocking scripted floods. One hundred per day accommodates power users and small writing groups sharing an IP, but prevents sustained automated abuse. Appeals and log viewing are not rate-limited since they don't invoke expensive detection.

---

## Known Limitations

**Formal academic human prose** is the most likely misclassification case. A literature-review paragraph with complex syntax and uniform sentence structure scores high on stylometry and burstiness (low variance) even when human-written. The false-positive bias and uncertain band mitigate but do not eliminate this — a human academic writer may see "Attribution unclear" and need to appeal. This is tied directly to Signal 2 and 3 measuring structural uniformity, which academic writing intentionally maintains.

---

## Spec Reflection

**How the spec helped:** Writing the three label variants and confidence thresholds in `planning.md` before coding prevented the common trap of implementing a binary 0.5 flip. The false-positive bias rule was also specified upfront, which directly shaped `scoring.py` and produced meaningfully different labels at 0.55 vs 0.95.

**Where implementation diverged:** The spec planned metadata as a simple optional field; in implementation, I added `image_description` as a separate multi-modal input that blends into the LLM score at 30% weight rather than running as a fully independent fifth signal. This felt more natural for a creative platform where image posts include alt-text descriptions.

---

## AI Usage

### Instance 1: Flask app skeleton and LLM signal

**Directed AI to:** Generate the Flask route structure, Groq structured JSON prompt, and SQLite audit log based on the detection signals section and architecture diagram from `planning.md`.

**Revised:** The initial prompt parsing was fragile — I added `_fallback_score()` using transition-word density for API failures, and tightened the JSON extraction regex. Also removed a proposed single-file structure in favor of separate `signals/` modules matching the spec.

### Instance 2: Ensemble scoring and false-positive bias

**Directed AI to:** Implement weighted combination and the disagreement cap rule from the uncertainty representation section.

**Revised:** AI generated a simple average without the bias cap. I added the explicit `if llm_high and stylo_low and burst_low: cap at 0.65` logic and verified with unit tests that the cap triggers correctly.

---

## Stretch Features

- **Ensemble detection:** 4 signals with documented weights (see Confidence Scoring)
- **Provenance certificate:** `POST /verify` grants "Verified Human Creator" badge
- **Analytics dashboard:** `GET /dashboard` — total submissions, attribution breakdown, appeal rate, 7-day avg confidence
- **Multi-modal support:** Optional `metadata` dict and `image_description` string on `/submit`

---

## Demo

See [DEMO_SCRIPT.md](DEMO_SCRIPT.md) for the step-by-step video recording guide.

---

## Project Structure

```
ai201-project4-provenance-guard/
├── app.py                 # Flask routes + rate limiter
├── config.py              # Thresholds, weights, API config
├── scoring.py             # Ensemble + false-positive bias
├── labels.py              # Transparency label text
├── certificate.py         # Verified-human credential
├── storage.py             # SQLite persistence + audit log
├── signals/
│   ├── llm_signal.py      # Groq classification
│   ├── stylometry.py      # Structural heuristics
│   ├── burstiness.py      # Sentence length variance
│   └── metadata.py        # Metadata heuristics
├── templates/dashboard.html
├── static/dashboard.css
├── planning.md
├── tests/test_scoring.py
└── requirements.txt
```
