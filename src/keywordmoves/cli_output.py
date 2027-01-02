"""Write machine-readable CLI stdout independently of the host text code page."""

from __future__ import annotations

import sys


def write_utf8_stdout(content: str) -> None:
    """Emit a complete UTF-8 document without mutating global stream encoding.

    Non-UTF-8 text wrappers (notably redirected Windows stdout) must not
    re-encode or discard provider Unicode. Text-only streams supplied by
    embedding callers or tests still receive the original Unicode string.
    """
    stream = sys.stdout
    binary = getattr(stream, "buffer", None)
    if binary is None:
        stream.write(content)
        stream.flush()
        return
    stream.flush()
    binary.write(content.encode("utf-8"))
    binary.flush()
