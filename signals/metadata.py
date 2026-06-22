AI_WRITING_TOOLS = {"chatgpt", "gpt", "claude", "copilot", "gemini", "bard", "jasper"}
HUMAN_WRITING_TOOLS = {"google docs", "word", "notion", "scrivener", "pages", "obsidian"}


def analyze(metadata: dict | None) -> float:
    """
    Return metadata-based AI-likelihood score 0-1.
    Returns 0.5 (neutral) when metadata is absent.
    """
    if not metadata:
        return 0.5

    score = 0.5

    revision_count = metadata.get("revision_count")
    if revision_count is not None:
        try:
            rc = int(revision_count)
            if rc >= 5:
                score -= 0.15
            elif rc >= 2:
                score -= 0.08
            elif rc == 0:
                score += 0.1
        except (TypeError, ValueError):
            pass

    draft_history = metadata.get("draft_history")
    if isinstance(draft_history, list):
        if len(draft_history) >= 3:
            score -= 0.12
        elif len(draft_history) >= 1:
            score -= 0.05
    elif isinstance(draft_history, str) and len(draft_history) > 100:
        score -= 0.08

    writing_tool = metadata.get("writing_tool", "")
    if isinstance(writing_tool, str):
        tool_lower = writing_tool.lower()
        if any(t in tool_lower for t in AI_WRITING_TOOLS):
            score += 0.2
        elif any(t in tool_lower for t in HUMAN_WRITING_TOOLS):
            score -= 0.1

    source = metadata.get("source", "")
    if isinstance(source, str) and source.lower() in ("ai_generated", "ai-assisted", "chatgpt"):
        score += 0.25

    return max(0.0, min(1.0, score))
