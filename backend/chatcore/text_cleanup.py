"""Thin display-layer cleanup for a model's response_text (the chat-bubble text).

Weaker local models (e.g. lfm2.5) sometimes emit escape sequences as LITERAL
text — the two characters backslash+n instead of a real newline, or the six
characters backslash+u+2+0+2+f instead of a narrow no-break space — which then
show up verbatim in the UI. This normalizes those back to the real characters.

Deliberately narrow: it only rewrites well-formed escape sequences and a known
tokenizer special-token leak. Ordinary text, and malformed escapes, pass through
byte-for-byte unchanged, so it can't corrupt legitimate content (a real "×", an
em dash, accented product names, etc.).
"""

import re

# Escape sequences emitted as literal text: \n, \t, and any well-formed \uXXXX
# (exactly four hex digits). A malformed \uXY or \uZZZZ does NOT match and is
# left untouched. Intentionally does not touch a lone "\\" or other escapes.
_ESCAPE_RE = re.compile(r"\\(u[0-9a-fA-F]{4}|n|t)")

# Tokenizer special-token leakage seen from local models, e.g. <|"|>.
_SPECIAL_TOKEN_RE = re.compile(r"<\|[^|]*\|>")


def _unescape(match: "re.Match[str]") -> str:
    body = match.group(1)
    if body == "n":
        return "\n"
    if body == "t":
        return "\t"
    return chr(int(body[1:], 16))  # \uXXXX -> the actual character


def clean_response_text(text: str) -> str:
    """Normalize response_text for display: turn literally-emitted escape
    sequences (\\n, \\t, \\uXXXX) into real characters and drop tokenizer
    special-token leaks. Never rewrites ordinary text or malformed escapes.

    Full emit_design_response{...} tool-syntax dumps are NOT stripped here — that
    can't be done with a simple, safe regex, and such output signals a fallback
    response handled by that layer instead.
    """
    if not text:
        return text
    text = _ESCAPE_RE.sub(_unescape, text)
    text = _SPECIAL_TOKEN_RE.sub("", text)
    return text
