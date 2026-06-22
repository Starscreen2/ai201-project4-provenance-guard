from scoring import attribution_from_confidence


def generate_label(confidence: float, attribution: str | None = None) -> str:
    attribution = attribution or attribution_from_confidence(confidence)

    if attribution == "likely_ai":
        pct = round(confidence * 100)
        return (
            f"Likely AI-generated — Our analysis found strong patterns consistent with "
            f"machine-written text (confidence: {pct}%). This label helps readers "
            f"understand how the content was produced."
        )

    if attribution == "likely_human":
        pct = round((1 - confidence) * 100)
        return (
            f"Likely human-written — Our analysis did not find significant AI-generation "
            f"signals (confidence: {pct}%). Attribution appears consistent with original "
            f"human authorship."
        )

    pct = round(confidence * 100)
    return (
        f"Attribution unclear — We could not determine authorship with confidence "
        f"(score: {pct}% toward AI). The creator may appeal for human review. "
        f"A mistaken AI label is taken seriously."
    )


VERIFIED_BADGE = (
    "Verified Human Creator — This creator completed additional verification steps. "
    "Original authorship attested."
)
