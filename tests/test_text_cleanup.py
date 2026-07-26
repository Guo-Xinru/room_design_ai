"""Unit tests for the response_text display cleanup."""

from backend.chatcore.text_cleanup import clean_response_text

# Note on notation: a Python "\\n" literal is the two characters backslash+n
# (the dirty input the model emits); "\n" is a real newline (the clean output).


def test_literal_newlines_become_real():
    assert clean_response_text("under $300:\\n\\n- GERSBY") == "under $300:\n\n- GERSBY"


def test_literal_tab_becomes_real():
    assert clean_response_text("col1\\tcol2") == "col1\tcol2"


def test_unicode_escape_becomes_real_char():
    # \u202f -> narrow no-break space; the leaked "60\u202f×\u202f180" case.
    assert clean_response_text("60\\u202f\u00d7\\u202f180 cm") == "60\u202f\u00d7\u202f180 cm"
    assert clean_response_text("x\\u0041y") == "xAy"


def test_normal_text_passes_through_unchanged():
    s = "A white bookshelf, 60 \u00d7 180 cm — $95. Great value! (50% off)"
    assert clean_response_text(s) == s


def test_malformed_unicode_escape_left_untouched():
    # Not four hex digits -> not a valid \uXXXX -> passes through verbatim.
    assert clean_response_text("bad \\uZZZZ here") == "bad \\uZZZZ here"
    assert clean_response_text("short \\u12 here") == "short \\u12 here"


def test_lone_backslash_not_touched():
    # A stray backslash that isn't one of the handled escapes is left as-is.
    assert clean_response_text("path C:\\room") == "path C:\\room"


def test_special_token_leak_stripped():
    assert clean_response_text('name <|"|> here') == "name  here"


def test_empty_and_plain():
    assert clean_response_text("") == ""
    assert clean_response_text("just plain text") == "just plain text"
