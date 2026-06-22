from config import (
    BIAS_CAP,
    LLM_HIGH_THRESHOLD,
    STRUCTURAL_LOW_THRESHOLD,
    THRESHOLD_LIKELY_AI,
    THRESHOLD_LIKELY_HUMAN,
    WEIGHT_BURST,
    WEIGHT_LLM,
    WEIGHT_META,
    WEIGHT_STYLO,
)


def _get_weights(has_metadata: bool) -> dict[str, float]:
    if has_metadata:
        return {
            "llm_score": WEIGHT_LLM,
            "stylo_score": WEIGHT_STYLO,
            "burst_score": WEIGHT_BURST,
            "meta_score": WEIGHT_META,
        }
    total = WEIGHT_LLM + WEIGHT_STYLO + WEIGHT_BURST
    return {
        "llm_score": WEIGHT_LLM / total,
        "stylo_score": WEIGHT_STYLO / total,
        "burst_score": WEIGHT_BURST / total,
        "meta_score": 0.0,
    }


def combine_signals(signals: dict[str, float]) -> float:
    """Weighted ensemble with false-positive bias."""
    has_metadata = bool(signals.get("meta_present"))

    weights = _get_weights(has_metadata)

    raw = sum(signals.get(k, 0.5) * w for k, w in weights.items())

    llm = signals.get("llm_score", 0.5)
    stylo = signals.get("stylo_score", 0.5)
    burst = signals.get("burst_score", 0.5)

    if (
        llm > LLM_HIGH_THRESHOLD
        and stylo < STRUCTURAL_LOW_THRESHOLD
        and burst < STRUCTURAL_LOW_THRESHOLD
    ):
        raw = min(raw, BIAS_CAP)

    return round(max(0.0, min(1.0, raw)), 3)


def attribution_from_confidence(confidence: float) -> str:
    if confidence >= THRESHOLD_LIKELY_AI:
        return "likely_ai"
    if confidence <= THRESHOLD_LIKELY_HUMAN:
        return "likely_human"
    return "uncertain"
