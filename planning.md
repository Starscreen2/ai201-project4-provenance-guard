# Provenance Guard — planning.md

> Complete this document before writing any implementation code.
> Update it before starting any stretch features.

---

## Detection Signals

Provenance Guard uses a **four-signal ensemble** (three required core signals plus one optional metadata signal for multi-modal support). Each signal returns a float score from **0.0 to 1.0**, where **higher = more likely AI-generated**.

### Signal 1: Groq LLM Classification (`llm_score`)

**What it measures:** Semantic and stylistic coherence holistically — formulaic transitions ("Furthermore," "It is important to note"), balanced hedging, and overly polished prose patterns typical of LLM output.

**Output format:** `llm_score` float 0–1. The model returns structured JSON with `ai_likelihood` and `reasoning`. On API failure, fallback heuristic scores transition-word density.

**Why human vs AI differs:** LLMs produce semantically coherent but statistically "average" prose. Humans — especially in casual writing — use irregular phrasing, typos, and idiosyncratic rhythm.

**Blind spot:** Edited AI output, non-native speakers writing formally, and academic prose that mimics AI's polished register.

### Signal 2: Stylometric Heuristics (`stylo_score`)

**What it measures:** Three structural metrics combined:
1. **Sentence-length variance** (coefficient of variation) — AI tends toward uniform sentence lengths
2. **Type-token ratio** (unique words / total words) — AI often uses broader but more predictable vocabulary
3. **Punctuation density** — AI uses more commas and em-dashes per word

**Output format:** `stylo_score` float 0–1. Each sub-metric normalized to 0–1 (low variance → high AI score), then averaged.

**Why human vs AI differs:** Human writing has natural burstiness in sentence structure; AI text is mechanically even.

**Blind spot:** Poetry with repetition, minimalist prose, and texts under ~30 words where statistics are unreliable.

### Signal 3: Burstiness (`burst_score`)

**What it measures:** Variance in word-count per sentence relative to the mean (burstiness index). AI-generated text clusters around a narrow band of sentence lengths; human text has high variance (short punchy sentences mixed with long ones).

**Output format:** `burst_score` float 0–1. Computed as `1 - min(burstiness_index / 2.0, 1.0)` where burstiness_index = std(word_counts) / mean(word_counts).

**Why human vs AI differs:** Humans naturally vary rhythm; LLMs default to medium-length sentences.

**Blind spot:** Very short texts (<3 sentences) where variance cannot be computed meaningfully (defaults to 0.5 neutral).

### Signal 4: Metadata Heuristics (`meta_score`) — Multi-modal stretch

**What it measures:** Optional `metadata` dict fields:
- `revision_count` — higher revisions suggest human drafting (lowers AI score)
- `draft_history` length — longer history = more human evidence
- `writing_tool` — known AI tools (e.g., "chatgpt") raise score; human tools lower it

**Output format:** `meta_score` float 0–1, or **0.5 neutral** when metadata is absent.

**Blind spot:** Spoofed metadata — a bad actor can fabricate revision history.

### Optional: Image Description (`image_description`)

When provided, a secondary LLM call assesses whether the image description reads as AI-generated. Blended into `llm_score` at 30% weight: `llm_score = 0.7 * text_llm + 0.3 * image_llm`.

### Ensemble Combination

**Weights (when metadata present):**
| Signal | Weight |
|--------|--------|
| LLM | 45% |
| Stylometry | 25% |
| Burstiness | 20% |
| Metadata | 10% |

**Weights (when metadata absent):** Metadata weight redistributed proportionally → LLM 50%, Stylometry 27.8%, Burstiness 22.2%.

**False-positive bias:** If `llm_score > 0.6` but both `stylo_score < 0.4` and `burst_score < 0.4`, cap final confidence at **0.65** (uncertain band) rather than labeling high-confidence AI. False positives (human labeled AI) are worse than false negatives on a writing platform.

```
raw_confidence = weighted_average(signals)
if llm_high and stylo_low and burst_low:
    confidence = min(raw_confidence, 0.65)
else:
    confidence = raw_confidence
```

---

## Uncertainty Representation

**What does 0.6 mean?** A confidence of 0.6 means "60% toward AI-generated" — not certainty. The system communicates this as **uncertain** because it falls in the middle band (0.38–0.72). A score of 0.6 should produce a visibly different label than 0.95.

**Calibration approach:**
- Individual signals normalized to 0–1 before weighting
- Weighted ensemble produces raw score
- False-positive bias adjusts upward-AI scores when structural signals disagree
- Three attribution bands map to labels:

| Range | Attribution | Label variant |
|-------|-------------|---------------|
| `>= 0.72` | `likely_ai` | High-confidence AI |
| `<= 0.38` | `likely_human` | High-confidence human |
| `0.38 – 0.72` | `uncertain` | Uncertain |

**Validation:** Test with four canonical inputs (clearly AI, clearly human, formal human borderline, lightly edited AI). Expect AI > 0.72, human < 0.38, borderline cases in 0.38–0.72.

---

## Transparency Label Design

Exact text for each variant (displayed to readers on the platform):

### High-confidence AI (`confidence >= 0.72`)

> Likely AI-generated — Our analysis found strong patterns consistent with machine-written text (confidence: {pct}%). This label helps readers understand how the content was produced.

`{pct}` = `round(confidence * 100)`

### High-confidence human (`confidence <= 0.38`)

> Likely human-written — Our analysis did not find significant AI-generation signals (confidence: {pct}%). Attribution appears consistent with original human authorship.

`{pct}` = `round((1 - confidence) * 100)` — expressed as human-confidence percentage

### Uncertain (`0.38 < confidence < 0.72`)

> Attribution unclear — We could not determine authorship with confidence (score: {pct}% toward AI). The creator may appeal for human review. A mistaken AI label is taken seriously.

`{pct}` = `round(confidence * 100)`

### Verified Human badge (stretch)

When a creator earns a provenance certificate via `POST /verify`:

> Verified Human Creator — This creator completed additional verification steps. Original authorship attested.

---

## Appeals Workflow

**Who can appeal:** Any creator who received a classification they disagree with. Identified by `content_id` from the original `/submit` response.

**Required information:**
- `content_id` (UUID from submission)
- `creator_reasoning` (free text explaining why they believe the classification is wrong)

**System actions on appeal:**
1. Look up submission by `content_id`; return 404 if not found
2. Update submission `status` from `classified` → `under_review`
3. Append audit log entry with: original classification, appeal timestamp, `creator_reasoning`, `status: under_review`
4. Return confirmation JSON

**What a human reviewer sees:** In the audit log (`GET /log`), an appeal entry shows the original `attribution`, `confidence`, all signal scores, the creator's reasoning, and `status: under_review`. A reviewer would manually re-read the content and either uphold or overturn the decision (manual review not implemented — status stays `under_review`).

**Not implemented:** Automated re-classification on appeal.

---

## Anticipated Edge Cases

1. **Formal academic human writing:** A literature-review paragraph with complex syntax and uniform sentence structure may score high on stylometry and burstiness (low variance) even when human-written. The false-positive bias and uncertain band protect against automatic high-confidence AI labels when the LLM alone flags it.

2. **Poetry with heavy repetition:** Short repeated lines produce low type-token ratio and low burstiness, mimicking AI uniformity. Stylometry will likely score this as AI even when human — the uncertain label and appeal path are the safety net.

3. **Very short text (<30 words):** Insufficient data for reliable stylometric or burstiness analysis. Signals default toward neutral (0.5); final confidence depends heavily on LLM signal.

4. **Lightly edited AI output:** A human who edits AI-generated drafts may pass LLM detection but still show AI-typical structure. Borderline scores (0.5–0.65) are expected; appeal workflow handles disputes.

5. **Spoofed metadata:** A creator could fabricate `revision_count` and `draft_history`. Metadata signal is weighted lowest (10%) and never alone determines attribution.

---

## Architecture

### Submission Flow

```
POST /submit {text, creator_id, metadata?, image_description?}
    │
    ▼
Rate Limiter (10/min, 100/day per IP)
    │
    ▼
┌─────────────────────────────────────────────┐
│  Detection Pipeline (parallel signals)    │
│  ├── llm_signal.py      → llm_score         │
│  ├── stylometry.py      → stylo_score       │
│  ├── burstiness.py      → burst_score       │
│  └── metadata.py        → meta_score        │
└─────────────────────────────────────────────┘
    │
    ▼
scoring.py — weighted ensemble + false-positive bias → confidence
    │
    ▼
labels.py — map confidence → attribution + label text
    │
    ▼
storage.py — SQLite: save submission + audit log entry
    │
    ▼
JSON response {content_id, attribution, confidence, label, signals, status}
```

### Appeal Flow

```
POST /appeal {content_id, creator_reasoning}
    │
    ▼
storage.py — lookup submission, update status → under_review
    │
    ▼
storage.py — append audit log entry with appeal details
    │
    ▼
JSON response {content_id, status, message}
```

### ASCII Diagram

```
[Client] --POST /submit--> [RateLimiter] --> [Signal1: LLM]
                                              [Signal2: Stylometry]
                                              [Signal3: Burstiness]
                                              [Signal4: Metadata?]
                                                    |
                                                    v
                                              [Scoring Engine]
                                                    |
                                                    v
                                              [Label Generator]
                                                    |
                              +---------------------+---------------------+
                              v                                           v
                        [SQLite Storage]                            [JSON Response]
                              |
                              v
                        [Audit Log] <--GET /log--

[Creator] --POST /appeal--> [Storage] --> [Audit Log] --> [Confirmation]

[Creator] --POST /verify--> [Certificate] --> [Storage] --> [Badge]

[Viewer] --GET /dashboard--> [Analytics HTML]
```

**Narrative:** A creator submits text through `POST /submit`. The rate limiter gates abuse. Four signals analyze the content in parallel, each producing a 0–1 score. The scoring engine combines them with documented weights and applies false-positive bias when signals disagree. The label generator maps the final confidence to one of three plain-language transparency labels. Everything is persisted to SQLite and logged. If the creator disagrees, they call `POST /appeal` with their reasoning; status moves to `under_review` and the appeal is logged alongside the original decision.

---

## AI Tool Plan

### M3: Submission endpoint + first signal

**Spec sections provided:** Detection Signals (Signal 1) + Architecture diagram

**Ask AI to generate:**
- Flask app skeleton with `POST /submit` route
- `signals/llm_signal.py` with Groq structured JSON prompt
- `storage.py` with SQLite audit log
- `GET /log` endpoint

**Verification:**
- `curl` POST /submit with sample text returns `content_id`, `attribution`, `confidence`, `label`
- `GET /log` shows structured JSON entry with `llm_score`
- Test `llm_signal.py` directly with AI vs human sample texts

### M4: Second + third signals + confidence scoring

**Spec sections provided:** Detection Signals (all) + Uncertainty Representation + Architecture diagram

**Ask AI to generate:**
- `signals/stylometry.py` and `signals/burstiness.py`
- `scoring.py` with weighted ensemble and false-positive bias

**Verification:**
- Run four canonical test inputs; print all signal scores separately
- Clearly AI text scores > 0.72; clearly human < 0.38
- Borderline cases land in 0.38–0.72
- Audit log records all individual signal scores

### M5: Production layer

**Spec sections provided:** Transparency Label Design + Appeals Workflow + Architecture diagram

**Ask AI to generate:**
- `labels.py` with three label variants
- `POST /appeal` endpoint
- Flask-Limiter on `/submit`

**Verification:**
- Submit inputs producing each of the three label variants
- Appeal updates status to `under_review` in log
- 12 rapid submits → 10×200, 2×429

### M6: Stretch features

**Spec sections provided:** Stretch feature sections above

**Ask AI to generate:**
- `certificate.py` + `POST /verify`
- `templates/dashboard.html` + `GET /dashboard` + `GET /api/stats`
- `signals/metadata.py` for multi-modal metadata scoring

**Verification:**
- Certificate issued on human/uncertain content
- Dashboard shows 4 metrics
- Submit with `metadata` and `image_description` fields works

---

## Stretch Features

### Ensemble Detection (3+ signals)
Implemented: LLM + Stylometry + Burstiness + optional Metadata. Documented weights and false-positive bias above.

### Provenance Certificate
`POST /verify` accepts `content_id`, `creator_id`, `verification_notes`. Grants `verified_human` status if original attribution is `likely_human` or `uncertain` (not `likely_ai` unless status is `under_review`). Badge text: "Verified Human Creator".

### Analytics Dashboard
`GET /dashboard` HTML page showing: total submissions, attribution breakdown, appeal rate, average confidence (7-day window).

### Multi-modal Support
`POST /submit` accepts optional `metadata` dict and `image_description` string. Metadata scored by heuristics; image description analyzed by LLM and blended into text LLM score.
