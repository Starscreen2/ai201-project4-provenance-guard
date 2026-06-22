# Demo Script — Provenance Guard

Record a **3–5 minute** video covering all six required moments. Run the server first:

```bash
cd ai201-project4-provenance-guard
source .venv/bin/activate
python app.py
```

---

## Moment 1: Text submission with structured response (~45 sec)

```bash
curl -s -X POST http://localhost:5001/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "The sun dipped below the horizon, painting the sky in hues of amber and rose. I sat on the porch, coffee in hand, watching the neighborhood slowly go quiet.", "creator_id": "demo-user-1"}' \
  | python -m json.tool
```

**Show on screen:** `content_id`, `attribution`, `confidence`, `label`, and `signals` in the JSON response.

**Save the `content_id`** for Moment 4.

---

## Moment 2: Transparency label in context (~30 sec)

Copy the `label` field from the response and display it as a reader would see it on a platform — e.g., paste into a text box styled as a content card with the label beneath.

Read the label aloud or highlight the plain-language text. Point out the confidence percentage embedded in the label.

---

## Moment 3: Confidence score difference (~60 sec)

Submit clearly AI text:

```bash
curl -s -X POST http://localhost:5001/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment.", "creator_id": "demo-user-2"}' \
  | python -m json.tool
```

Submit borderline text:

```bash
curl -s -X POST http://localhost:5001/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "I have been thinking a lot about remote work lately. There are genuine tradeoffs — flexibility and no commute on one side, isolation and blurred work-life boundaries on the other. Studies show productivity varies widely by individual and role type.", "creator_id": "demo-user-3"}' \
  | python -m json.tool
```

**Show on screen:** Side-by-side `confidence` values and different `label` text. Note how 0.85 vs 0.55 produce meaningfully different labels.

---

## Moment 4: Appeal submitted and in audit log (~45 sec)

Replace `PASTE-CONTENT-ID` with the `content_id` from Moment 1:

```bash
curl -s -X POST http://localhost:5001/appeal \
  -H "Content-Type: application/json" \
  -d '{"content_id": "PASTE-CONTENT-ID", "creator_reasoning": "I wrote this myself from personal experience. I am a non-native English speaker and my writing style may appear more formal than typical."}' \
  | python -m json.tool
```

Then show the audit log:

```bash
curl -s http://localhost:5001/log | python -m json.tool
```

**Show on screen:** Appeal entry with `"status": "under_review"` and `appeal_reasoning` populated.

---

## Moment 5: Rate limiting behavior (~45 sec)

In a separate terminal, run 12 rapid requests:

```bash
for i in $(seq 1 12); do
  curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:5001/submit \
    -H "Content-Type: application/json" \
    -d '{"text": "Rate limit test submission.", "creator_id": "ratelimit-test"}'
done
```

**Show on screen:** First 10 responses are `200`, last 2 are `429`.

---

## Moment 6: Audit log with 3+ entries (~30 sec)

```bash
curl -s http://localhost:5001/log | python -m json.tool
```

**Show on screen:** At least 3 structured entries with `content_id`, `confidence`, signal scores, and timestamps. Include the appeal entry from Moment 4.

**Optional stretch demo:** Open `http://localhost:5001/dashboard` in a browser and briefly show the analytics metrics.

---

## Checklist before submitting

- [ ] Submission returns attribution, confidence, and label
- [ ] Label text shown in reader context
- [ ] Two different confidence scores compared
- [ ] Appeal appears in audit log with `under_review`
- [ ] Rate limit 429 responses shown
- [ ] Audit log has 3+ structured entries
- [ ] Video is 3–5 minutes
