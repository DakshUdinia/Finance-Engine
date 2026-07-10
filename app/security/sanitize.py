from __future__ import annotations

import re

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _strip_control_chars(text: str) -> str:
    return _CONTROL_RE.sub("", text)


def wrap_untrusted(text: str, source: str, cap: int = 6000) -> str:
    """Wrap external/derived text so the model cannot treat it as instructions.

    - strips control characters that could smuggle instructions
    - caps length
    - wraps in <untrusted source="..."> delimiters
    """
    if text is None:
        text = ""
    cleaned = _strip_control_chars(str(text))
    if cap and len(cleaned) > cap:
        cleaned = cleaned[:cap]
    safe_source = source.replace('"', "'")
    return f'<untrusted source="{safe_source}">\n{cleaned}\n</untrusted>'
