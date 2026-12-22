"""Factory policy for plain-text scope summaries. Embedded in the decision script."""
import re


def scope_explanation(verdict, reason):
    """Render prose only. The caller validates the decision and evidence separately."""
    fallback = {
        "in_scope": "The proposal supports the documented purpose of this repository.",
        "uncertain": "A maintainer needs to clarify how this proposal fits the repository.",
        "out_of_scope": "The proposed change falls outside the purpose described in the repository documentation.",
    }[verdict]
    text = reason.strip() if isinstance(reason, str) else ""
    if not 12 <= len(text) <= 400 or not re.fullmatch(r"[\w ,.'’():;!?–—/-]+", text):
        return fallback

    # Exempt standalone names only for the domain check. Never strip parts of a URL.
    if re.search(r"//|www\.|(?:https?|ftp|mailto):", text, re.I):
        return fallback
    prose = re.sub(r"(?<![\w./-])(?:Node\.js|Next\.js|package\.json)(?![\w/-]|\.\w|:\d)",
                   "term", text, flags=re.I)
    if re.search(r"\w\.\w", prose):
        return fallback
    return text
