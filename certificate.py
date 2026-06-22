from labels import VERIFIED_BADGE
from storage import get_certificate, get_submission, save_certificate


def issue_certificate(content_id: str, creator_id: str, verification_notes: str) -> dict:
    submission = get_submission(content_id)
    if submission is None:
        return {"error": "Content not found", "status_code": 404}

    if submission["creator_id"] != creator_id:
        return {"error": "Creator ID does not match submission", "status_code": 403}

    attribution = submission["attribution"]
    status = submission["status"]

    if attribution == "likely_ai" and status != "under_review":
        return {
            "error": (
                "Cannot issue verified human certificate for high-confidence AI "
                "classification. Submit an appeal first."
            ),
            "status_code": 400,
        }

    if not verification_notes or not verification_notes.strip():
        return {"error": "verification_notes is required", "status_code": 400}

    save_certificate(content_id, creator_id, verification_notes)

    return {
        "content_id": content_id,
        "certificate_status": "verified_human",
        "badge_text": VERIFIED_BADGE,
        "status_code": 200,
    }


def get_badge_for_content(content_id: str) -> str | None:
    cert = get_certificate(content_id)
    if cert:
        return VERIFIED_BADGE
    return None
