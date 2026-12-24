"""The detection rules. No AI here: every rule compares a value with a threshold.

A rule looks at one client and returns an anomaly, or None if all is well.
"""

from datetime import datetime
from typing import Any

Client = dict[str, Any]
Config = dict[str, Any]
Anomaly = dict[str, str]


def check_disk(client: Client, now: datetime, config: Config) -> Anomaly | None:
    """The disk is almost full."""
    used = client["disk_used_pct"]
    limit = config["disk_max_pct"]
    if used <= limit:
        return None
    return {
        "client": client["name"],
        "type": "disk_full",
        "severity": "critical",
        "evidence": f"disk used {used:.1f}%, limit {limit}%",
        "since": over_limit_since(client, "disk_used_pct", limit),
    }


def check_gpu_temperature(client: Client, now: datetime, config: Config) -> Anomaly | None:
    """The GPU is too hot."""
    temperature = client["gpu_temp_c"]
    limit = config["gpu_max_c"]
    if temperature <= limit:
        return None
    return {
        "client": client["name"],
        "type": "gpu_overheat",
        "severity": "critical",
        "evidence": f"GPU at {temperature:.1f} C, limit {limit} C",
        "since": over_limit_since(client, "gpu_temp_c", limit),
    }


def check_heartbeat(client: Client, now: datetime, config: Config) -> Anomaly | None:
    """Checking if the pc is online."""
    last = datetime.fromisoformat(client["last_heartbeat"])
    age = (now - last).total_seconds()
    limit = config["heartbeat_max_age_s"]
    if age <= limit:
        return None
    return {
        "client": client["name"],
        "type": "offline",
        "severity": "critical",
        "evidence": f"not responding for {age:.0f} s, limit {limit} s",
        "since": client["last_heartbeat"],
    }


# Every rule in this list runs on every client.
RULES = [check_disk, check_gpu_temperature, check_heartbeat]


def over_limit_since(client: Client, metric: str, limit: float) -> str:
    """Go back through the history to find when the metric went over the limit."""
    since = client["last_heartbeat"]
    for reading in reversed(client["history"]):
        if reading[metric] <= limit:
            break
        since = reading["time"]
    return since


def find_anomalies(snapshot: dict[str, Any], config: Config) -> list[Anomaly]:
    """Run every rule on every client of a snapshot (the content of clients.json)."""
    now = datetime.fromisoformat(snapshot["time"])  # the lab's clock, not the real one
    anomalies = []
    for client in snapshot["clients"].values():
        for rule in RULES:
            anomaly = rule(client, now, config)
            if anomaly is not None:
                anomalies.append(anomaly)
    return anomalies
