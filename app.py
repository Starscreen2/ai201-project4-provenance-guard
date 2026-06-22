import hashlib

from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from certificate import get_badge_for_content, issue_certificate
from config import RATE_LIMIT_SUBMIT
from labels import generate_label
from scoring import attribution_from_confidence, combine_signals
from signals import burstiness, llm_signal, metadata, stylometry
import storage

app = Flask(__name__)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)

storage.init_db()


@app.route("/")
def index():
    return redirect(url_for("dashboard"))


def _run_pipeline(
    text: str,
    metadata_dict: dict | None = None,
    image_description: str | None = None,
) -> tuple[float, str, dict[str, float]]:
    llm_score = llm_signal.analyze_with_image_description(text, image_description)
    stylo_score = stylometry.analyze(text)
    burst_score = burstiness.analyze(text)

    has_metadata = metadata_dict is not None and len(metadata_dict) > 0
    meta_score = metadata.analyze(metadata_dict) if has_metadata else 0.5

    signals = {
        "llm_score": round(llm_score, 3),
        "stylo_score": round(stylo_score, 3),
        "burst_score": round(burst_score, 3),
        "meta_score": round(meta_score, 3),
        "meta_present": has_metadata,
    }

    confidence = combine_signals(signals)
    attribution = attribution_from_confidence(confidence)
    return confidence, attribution, signals


@app.route("/submit", methods=["POST"])
@limiter.limit(RATE_LIMIT_SUBMIT)
def submit():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "").strip()
    creator_id = data.get("creator_id", "").strip()

    if not text:
        return jsonify({"error": "text is required"}), 400
    if not creator_id:
        return jsonify({"error": "creator_id is required"}), 400

    metadata_dict = data.get("metadata")
    image_description = data.get("image_description")

    confidence, attribution, signals = _run_pipeline(
        text, metadata_dict, image_description
    )
    label = generate_label(confidence, attribution)
    text_hash = hashlib.sha256(text.encode()).hexdigest()[:16]

    content_id = storage.save_submission(
        creator_id=creator_id,
        text_hash=text_hash,
        attribution=attribution,
        confidence=confidence,
        label=label,
        signals=signals,
    )

    audit_entry = {
        "content_id": content_id,
        "creator_id": creator_id,
        "attribution": attribution,
        "confidence": confidence,
        "llm_score": signals["llm_score"],
        "stylo_score": signals["stylo_score"],
        "burst_score": signals["burst_score"],
        "meta_score": signals["meta_score"],
        "status": "classified",
        "event": "submission",
    }
    storage.append_audit_entry(audit_entry)

    badge = get_badge_for_content(content_id)
    response = {
        "content_id": content_id,
        "attribution": attribution,
        "confidence": confidence,
        "label": label,
        "signals": signals,
        "status": "classified",
    }
    if badge:
        response["badge_text"] = badge

    return jsonify(response)


@app.route("/appeal", methods=["POST"])
def appeal():
    data = request.get_json(silent=True) or {}
    content_id = data.get("content_id", "").strip()
    creator_reasoning = data.get("creator_reasoning", "").strip()

    if not content_id:
        return jsonify({"error": "content_id is required"}), 400
    if not creator_reasoning:
        return jsonify({"error": "creator_reasoning is required"}), 400

    submission = storage.get_submission(content_id)
    if submission is None:
        return jsonify({"error": "Content not found"}), 404

    storage.update_appeal(content_id, creator_reasoning)

    audit_entry = {
        "content_id": content_id,
        "creator_id": submission["creator_id"],
        "attribution": submission["attribution"],
        "confidence": submission["confidence"],
        "llm_score": submission["signals"].get("llm_score"),
        "stylo_score": submission["signals"].get("stylo_score"),
        "burst_score": submission["signals"].get("burst_score"),
        "meta_score": submission["signals"].get("meta_score"),
        "status": "under_review",
        "appeal_reasoning": creator_reasoning,
        "event": "appeal",
    }
    storage.append_audit_entry(audit_entry)

    return jsonify(
        {
            "content_id": content_id,
            "status": "under_review",
            "message": "Appeal received. Your content is now under review.",
        }
    )


@app.route("/verify", methods=["POST"])
def verify():
    data = request.get_json(silent=True) or {}
    content_id = data.get("content_id", "").strip()
    creator_id = data.get("creator_id", "").strip()
    verification_notes = data.get("verification_notes", "").strip()

    result = issue_certificate(content_id, creator_id, verification_notes)
    status_code = result.pop("status_code", 200)
    if "error" in result:
        return jsonify(result), status_code

    storage.append_audit_entry(
        {
            "content_id": content_id,
            "creator_id": creator_id,
            "event": "verification",
            "certificate_status": result["certificate_status"],
            "verification_notes": verification_notes,
            "status": "verified_human",
        }
    )
    return jsonify(result)


@app.route("/log", methods=["GET"])
def audit_log():
    limit = request.args.get("limit", 20, type=int)
    entries = storage.get_audit_log(limit=limit)
    return jsonify({"entries": entries})


@app.route("/content/<content_id>", methods=["GET"])
def get_content(content_id: str):
    submission = storage.get_submission(content_id)
    if submission is None:
        return jsonify({"error": "Content not found"}), 404
    badge = get_badge_for_content(content_id)
    if badge:
        submission["badge_text"] = badge
    cert = storage.get_certificate(content_id)
    if cert:
        submission["certificate"] = cert
    return jsonify(submission)


@app.route("/api/stats", methods=["GET"])
def api_stats():
    return jsonify(storage.get_stats())


@app.route("/dashboard", methods=["GET"])
def dashboard():
    stats = storage.get_stats()
    return render_template("dashboard.html", stats=stats)


if __name__ == "__main__":
    app.run(debug=True, port=5001)
