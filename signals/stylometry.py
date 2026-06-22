import math
import re


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"[.!?]+", text)
    return [p.strip() for p in parts if p.strip()]


def _sentence_length_variance_score(sentences: list[str]) -> float:
    if len(sentences) < 2:
        return 0.5
    lengths = [len(s.split()) for s in sentences]
    mean = sum(lengths) / len(lengths)
    if mean == 0:
        return 0.5
    variance = sum((l - mean) ** 2 for l in lengths) / len(lengths)
    cv = math.sqrt(variance) / mean
    # Low CV (uniform sentences) -> high AI score
    return max(0.0, min(1.0, 1.0 - cv))


def _type_token_ratio_score(text: str) -> float:
    words = re.findall(r"\b[a-zA-Z]+\b", text.lower())
    if len(words) < 5:
        return 0.5
    ttr = len(set(words)) / len(words)
    # Very high TTR can be human (diverse vocab); very low TTR repetitive
    # AI tends toward mid-high TTR with predictable words — score high when TTR is moderate-low
    if ttr < 0.4:
        return 0.7
    if ttr < 0.55:
        return 0.55
    if ttr > 0.75:
        return 0.25
    return 0.45


def _punctuation_density_score(text: str) -> float:
    words = text.split()
    if not words:
        return 0.5
    punct_count = sum(1 for c in text if c in ",;:-—")
    density = punct_count / len(words)
    # AI tends to use more punctuation per word
    if density > 0.35:
        return 0.75
    if density > 0.2:
        return 0.55
    return 0.3


def analyze(text: str) -> float:
    """Return stylometric AI-likelihood score 0-1."""
    if not text or not text.strip():
        return 0.5

    sentences = _split_sentences(text)
    scores = [
        _sentence_length_variance_score(sentences),
        _type_token_ratio_score(text),
        _punctuation_density_score(text),
    ]
    return sum(scores) / len(scores)
