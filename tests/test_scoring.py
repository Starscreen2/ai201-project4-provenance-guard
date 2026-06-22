"""Tests for scoring pipeline and label generation."""

import pytest

from labels import generate_label
from scoring import attribution_from_confidence, combine_signals
from signals import burstiness, stylometry

CLEARLY_AI = (
    "Artificial intelligence represents a transformative paradigm shift in modern society. "
    "It is important to note that while the benefits of AI are numerous, it is equally "
    "essential to consider the ethical implications. Furthermore, stakeholders across "
    "various sectors must collaborate to ensure responsible deployment."
)

CLEARLY_HUMAN = (
    "ok so i finally tried that new ramen place downtown and honestly? "
    "underwhelming. the broth was fine but they put WAY too much sodium in it and "
    "i was thirsty for like three hours after. my friend got the spicy version and "
    "said it was better. probably won't go back unless someone drags me there"
)

BORDERLINE_FORMAL = (
    "The relationship between monetary policy and asset price inflation has been "
    "extensively studied in the literature. Central banks face a fundamental tension "
    "between their mandate for price stability and the unintended consequences of "
    "prolonged low interest rates on equity and real estate valuations."
)

BORDERLINE_EDITED_AI = (
    "I've been thinking a lot about remote work lately. There are genuine tradeoffs — "
    "flexibility and no commute on one side, isolation and blurred work-life boundaries "
    "on the other. Studies show productivity varies widely by individual and role type."
)


def _heuristic_pipeline(text: str) -> tuple[float, str]:
    """Run stylometry + burstiness only (no API) for deterministic tests."""
    signals = {
        "llm_score": 0.5,
        "stylo_score": stylometry.analyze(text),
        "burst_score": burstiness.analyze(text),
        "meta_score": 0.5,
        "meta_present": False,
    }
    confidence = combine_signals(signals)
    attribution = attribution_from_confidence(confidence)
    return confidence, attribution


def test_stylometry_ai_higher_than_human():
    ai_stylo = stylometry.analyze(CLEARLY_AI)
    human_stylo = stylometry.analyze(CLEARLY_HUMAN)
    assert ai_stylo > human_stylo


def test_burstiness_ai_higher_than_human():
    ai_burst = burstiness.analyze(CLEARLY_AI)
    human_burst = burstiness.analyze(CLEARLY_HUMAN)
    assert ai_burst > human_burst


def test_heuristic_scores_differ_across_inputs():
    ai_conf, _ = _heuristic_pipeline(CLEARLY_AI)
    human_conf, _ = _heuristic_pipeline(CLEARLY_HUMAN)
    assert ai_conf > human_conf


def test_false_positive_bias_caps_confidence():
    signals = {
        "llm_score": 0.85,
        "stylo_score": 0.25,
        "burst_score": 0.30,
        "meta_score": 0.5,
        "meta_present": False,
    }
    confidence = combine_signals(signals)
    assert confidence <= 0.65


def test_attribution_thresholds():
    assert attribution_from_confidence(0.80) == "likely_ai"
    assert attribution_from_confidence(0.25) == "likely_human"
    assert attribution_from_confidence(0.55) == "uncertain"


def test_three_label_variants_distinct():
    ai_label = generate_label(0.85, "likely_ai")
    human_label = generate_label(0.20, "likely_human")
    uncertain_label = generate_label(0.55, "uncertain")

    assert "AI-generated" in ai_label
    assert "human-written" in human_label
    assert "unclear" in uncertain_label
    assert ai_label != human_label != uncertain_label


def test_labels_include_percentage():
    ai_label = generate_label(0.85, "likely_ai")
    assert "85%" in ai_label

    human_label = generate_label(0.20, "likely_human")
    assert "80%" in human_label
