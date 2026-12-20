"""Load an agent's system prompt from prompts/ and compute its version.

The version is the first 10 hex characters of the file's SHA-256, so any edit to a
prompt changes the version recorded in the trace (step 3), and results can always be
tied to the exact prompt that produced them.
"""

from __future__ import annotations

import hashlib
from pathlib import Path


def load_prompt(name: str, prompts_dir: str | Path = "prompts") -> tuple[str, str]:
    text = (Path(prompts_dir) / f"{name}.md").read_text(encoding="utf-8")
    return text, hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]
