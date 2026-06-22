import json
import re

from groq import Groq

from config import GROQ_API_KEY, LLM_MODEL

AI_TRANSITIONS = [
    "furthermore",
    "moreover",
    "it is important to note",
    "in conclusion",
    "additionally",
    "it is worth noting",
    "in today's",
    "paradigm",
    "landscape",
    "delve",
    "comprehensive",
    "multifaceted",
    "nuanced",
    "leverage",
    "utilize",
    "facilitate",
    "robust",
    "seamless",
]


def _get_client() -> Groq:
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is not set. Add it to your .env file.")
    return Groq(api_key=GROQ_API_KEY)


def _fallback_score(text: str) -> float:
    """Heuristic fallback when Groq API is unavailable."""
    lower = text.lower()
    hits = sum(1 for phrase in AI_TRANSITIONS if phrase in lower)
    word_count = max(len(text.split()), 1)
    density = hits / (word_count / 50)
    return min(density * 0.25 + 0.3, 1.0)


def _parse_llm_response(content: str) -> float:
    try:
        data = json.loads(content)
        score = float(data.get("ai_likelihood", 0.5))
        return max(0.0, min(1.0, score))
    except (json.JSONDecodeError, TypeError, ValueError):
        match = re.search(r"0\.\d+", content)
        if match:
            return max(0.0, min(1.0, float(match.group())))
        return 0.5


def analyze_text(text: str) -> float:
    """Return ai_likelihood score 0-1 for the given text."""
    if not text or not text.strip():
        return 0.5

    prompt = f"""Analyze the following text and assess how likely it was written by AI versus a human.

Consider: formulaic transitions, hedging language, overly polished prose, uniform structure, and generic phrasing typical of LLM output.

Respond with ONLY valid JSON in this exact format:
{{"ai_likelihood": <float 0.0-1.0>, "reasoning": "<brief explanation>"}}

Text to analyze:
\"\"\"
{text[:3000]}
\"\"\""""

    try:
        client = _get_client()
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=200,
        )
        content = response.choices[0].message.content or ""
        return _parse_llm_response(content)
    except Exception:
        return _fallback_score(text)


def analyze_with_image_description(text: str, image_description: str | None) -> float:
    """Blend text LLM score with optional image description analysis."""
    text_score = analyze_text(text)
    if not image_description or not image_description.strip():
        return text_score
    image_score = analyze_text(image_description)
    return 0.7 * text_score + 0.3 * image_score
