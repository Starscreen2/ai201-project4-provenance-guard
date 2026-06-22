import re


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"[.!?]+", text)
    return [p.strip() for p in parts if p.strip()]


def analyze(text: str) -> float:
    """
    Return burstiness-based AI-likelihood score 0-1.
    Low burstiness (uniform sentence lengths) -> high AI score.
    """
    if not text or not text.strip():
        return 0.5

    sentences = _split_sentences(text)
    if len(sentences) < 3:
        return 0.5

    word_counts = [len(s.split()) for s in sentences]
    mean = sum(word_counts) / len(word_counts)
    if mean == 0:
        return 0.5

    variance = sum((w - mean) ** 2 for w in word_counts) / len(word_counts)
    burstiness_index = (variance ** 0.5) / mean

    # High burstiness -> human -> low AI score
    ai_score = 1.0 - min(burstiness_index / 2.0, 1.0)
    return max(0.0, min(1.0, ai_score))
