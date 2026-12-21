"""Reading and writing the files in the state folder."""

import json
import os
import time
from pathlib import Path
from typing import Any

STATE_DIR = Path("state")


def reset_state(state_dir: Path) -> None:
    """Delete what the previous run left, so every run starts from a clean lab."""
    for folder in ("logs", "commands"):
        (state_dir / folder).mkdir(parents=True, exist_ok=True)
    for pattern in ("clients.json", "events.jsonl", "logs/*.log", "commands/*.json"):
        for path in state_dir.glob(pattern):
            path.unlink()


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


def append_event(state_dir: Path, event: dict[str, str]) -> None:
    """Add one line to the event register: what really happened in the lab."""
    with open(state_dir / "events.jsonl", "a", encoding="utf-8") as events_file:
        events_file.write(json.dumps(event) + "\n")


def send_command(state_dir: Path, command: dict[str, str]) -> None:
    """Leave a request for the running simulator, one file per request."""
    # The time puts the requests in order, the process id keeps the names unique.
    file_name = f"{time.time_ns()}-{os.getpid()}.json"
    write_json(state_dir / "commands" / file_name, command)


def take_commands(state_dir: Path) -> list[dict[str, str]]:
    """Read and delete the waiting requests, oldest first."""
    commands = []
    for path in sorted((state_dir / "commands").glob("*.json")):
        commands.append(json.loads(path.read_text(encoding="utf-8")))
        path.unlink()
    return commands
