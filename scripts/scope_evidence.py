"""Check scope citations against the source text and ordinary Markdown emphasis."""
import re


_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_INLINE = re.compile(
    r"(?P<code>(?<!`)(?P<ticks>`+)(?!`).*?(?<!`)(?P=ticks)(?!`))"
    r"|(?<![\w*\\_])(?P<mark>\*{1,3}|_{1,3})"
    r"(?P<text>[^*_\s`\\](?:[^*_`\\]*?[^*_\s`\\])?)"
    r"(?P=mark)(?![\w*_])"
)


def scope_evidence_matches(documentation, quote):
    if not 8 <= len(quote) <= 240:
        return False
    if quote in documentation:
        return True

    fence = ""
    for line in documentation.splitlines():
        opening = _FENCE.match(line)
        if fence:
            if opening and opening[1].startswith(fence) and not opening[2].strip():
                fence = ""
            continue
        if opening:
            fence = opening[1]
            continue
        if line.startswith(("    ", "\t")) or "\\" in line:
            continue
        plain = _INLINE.sub(lambda match: match["text"] or match[0], line)
        if quote in plain:
            return True
    return False
