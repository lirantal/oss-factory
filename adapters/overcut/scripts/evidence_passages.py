"""Index bounded source text for a model to cite by reference."""
def evidence_passages(source, *, limit):
    passage_size = 600
    passages = {}
    remaining = source[:limit].strip()
    while remaining:
        window = remaining[:passage_size]
        end = len(window)
        if len(remaining) > passage_size:
            # Prefer a paragraph boundary. Keep each split at least half a passage
            # apart so short paragraphs cannot inflate the model handoff.
            midpoint = passage_size // 2
            paragraph = window.rfind("\n\n", midpoint)
            whitespace = max(window.rfind(char, midpoint) for char in " \t\n\r")
            if paragraph >= midpoint:
                end = paragraph
            elif whitespace >= midpoint:
                end = whitespace
        passages[f"p{len(passages) + 1}"] = remaining[:end].rstrip()
        remaining = remaining[end:].lstrip()
    return passages
