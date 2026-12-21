"""Reading and writing the files in the state folder."""

import json
import os
from pathlib import Path
from typing import Any

STATE_DIR = Path("state")


def reset_state(state_dir: Path) -> None:
    """Delete what the previous run left, so every run starts from a clean lab."""
    (state_dir / "logs").mkdir(parents=True, exist_ok=True)
    (state_dir / "clients.json").unlink(missing_ok=True)
    for log_file in (state_dir / "logs").glob("*.log"):
        log_file.unlink()


def write_json(path: Path, data: Any) -> None:
    """Replace a JSON file in one step.

    The monitor may read while we write. Writing to a temporary file and renaming
    it means a reader sees the old version or the new one, never half a file.
    """
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def append_log(state_dir: Path, client_name: str, lines: list[str]) -> None:
    if not lines:
        return
    with open(state_dir / "logs" / f"{client_name}.log", "a", encoding="utf-8") as log_file:
        log_file.write("\n".join(lines) + "\n")
