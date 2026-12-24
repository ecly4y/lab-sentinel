"""The simulated lab: what a client looks like and how it changes at every tick.

Nothing here touches the disk or waits: tick() only changes the Lab in memory.
"""

import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from labsim import faults

TICK_SECONDS = 10
HISTORY_LENGTH = 20    # past readings kept for each client
LOG_EVERY_TICKS = 6    # write metrics and fault messages in the log once a minute

# A client is a plain dict, so it goes to and from JSON without conversions.
Client = dict[str, Any]

# name, GPU model, operating system, driver version
FLEET = [
    ("client-01", "RTX 4090", "Ubuntu 24.04", "570.86"),
    ("client-02", "RTX 4090", "Windows 11", "572.16"),
    ("client-03", "RTX 4080", "Ubuntu 24.04", "570.86"),
    ("client-04", "RTX 4070", "Windows 11", "572.16"),
    ("client-05", "RTX 5090", "Ubuntu 24.04", "570.86"),
    ("client-06", "RTX 5080", "Ubuntu 22.04", "565.77"),
]

# metric: (normal value when idle, normal value during a job, noise per tick)
METRICS = {
    "cpu_temp_c": (42.0, 62.0, 0.8),
    "gpu_temp_c": (45.0, 72.0, 0.8),
    "disk_used_pct": (55.0, 55.0, 0.2),
    "ram_used_pct": (25.0, 60.0, 1.0),
    "latency_ms": (2.0, 2.0, 0.2),
    "packet_loss_pct": (0.0, 0.0, 0.02),
}

# The metrics that go in the history: those the monitor has to see over time.
HISTORY_METRICS = ("gpu_temp_c", "disk_used_pct", "packet_loss_pct")


@dataclass
class Lab:
    """Everything the simulator has to remember between two ticks."""

    now: datetime               # simulated clock, not the real one
    rng: random.Random          # the only source of randomness, so a seed repeats a run
    clients: dict[str, Client]
    ticks: int = 0
    jobs_created: int = 0
    active_faults: dict[str, str] = field(default_factory=dict)  # client -> fault


def iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def create_lab(start: datetime, seed: int | None = None) -> Lab:
    """Build a healthy lab where every client has just started a job."""
    lab = Lab(now=start, rng=random.Random(seed), clients={})
    for name, gpu_model, os_name, driver_version in FLEET:
        lab.clients[name] = {
            "name": name,
            "gpu_model": gpu_model,
            "os": os_name,
            "driver_version": driver_version,
            "last_heartbeat": iso(start),
            **{metric: busy for metric, (_, busy, _) in METRICS.items()},
            "job": new_job(lab),
            "history": [],
        }
    return lab


def new_job(lab: Lab) -> dict[str, Any]:
    lab.jobs_created += 1
    return {
        "id": f"job-{lab.jobs_created:04d}",
        "status": "running",
        "started_at": iso(lab.now),
        "expected_duration_s": lab.rng.randrange(300, 901, 60),
    }


def start_fault(lab: Lab, client_name: str, fault: str) -> dict[str, str]:
    """Break a client and return the event to record. One fault per client at a time."""
    event = {"time": iso(lab.now), "type": "fault_injected", "client": client_name, "fault": fault}
    if client_name in lab.active_faults:
        event["type"] = "fault_ignored"
        event["reason"] = f"{client_name} already has {lab.active_faults[client_name]}"
    else:
        lab.active_faults[client_name] = fault
    return event


def start_random_faults(lab: Lab, faults_per_hour: float) -> list[dict[str, str]]:
    """Break healthy clients at random, faults_per_hour times each on average."""
    chance_per_tick = faults_per_hour * TICK_SECONDS / 3600
    return [
        start_fault(lab, name, lab.rng.choice(faults.FAULT_NAMES))
        for name in lab.clients
        if name not in lab.active_faults and lab.rng.random() < chance_per_tick
    ]


def tick(lab: Lab) -> dict[str, list[str]]:
    """Advance the lab by TICK_SECONDS and return the new log lines of each client."""
    lab.now += timedelta(seconds=TICK_SECONDS)
    lab.ticks += 1
    logs: dict[str, list[str]] = {}
    for name, client in lab.clients.items():
        fault = lab.active_faults.get(name)
        if fault == "offline":
            continue  # nothing is reported: every value stays as it was, heartbeat included
        abnormal_values, fault_messages = {}, []
        if fault:
            abnormal_values, fault_messages = faults.EFFECTS[fault](client)

        save_reading(client)
        messages = update_job(lab, client)
        update_metrics(lab, client, abnormal_values)
        client["last_heartbeat"] = iso(lab.now)
        if lab.ticks % LOG_EVERY_TICKS == 0:
            messages += [metrics_message(client), *fault_messages]
        logs[name] = [f"{iso(lab.now)} {message}" for message in messages]
    return logs


def snapshot(lab: Lab) -> dict[str, Any]:
    """What the monitor can see: the clients, and the time to know how old a heartbeat is."""
    return {"time": iso(lab.now), "clients": lab.clients}


def save_reading(client: Client) -> None:
    """Copy the current values into the history, before the tick replaces them."""
    reading = {"time": client["last_heartbeat"]}
    for metric in HISTORY_METRICS:
        reading[metric] = client[metric]
    client["history"] = (client["history"] + [reading])[-HISTORY_LENGTH:]


def update_job(lab: Lab, client: Client) -> list[str]:
    """Complete the running job or start the next one. Return the log messages."""
    job = client["job"]
    if job["status"] == "running":
        elapsed = (lab.now - datetime.fromisoformat(job["started_at"])).total_seconds()
        # From 80% of the expected duration on, a job has a 20% chance per tick to end.
        if elapsed >= 0.8 * job["expected_duration_s"] and lab.rng.random() < 0.2:
            job["status"] = "completed"
            return [f"INFO runner: {job['id']} completed in {elapsed:.0f}s"]
    elif lab.rng.random() < 0.5:
        client["job"] = job = new_job(lab)
        return [f"INFO runner: {job['id']} started, expected {job['expected_duration_s']}s"]
    return []


def update_metrics(lab: Lab, client: Client, abnormal_values: dict[str, float]) -> None:
    """Move every metric 30% of the way to its target, plus some noise.

    The target is the normal value, unless a fault imposes an abnormal one.
    """
    busy = client["job"]["status"] == "running"
    for metric, (idle_value, busy_value, noise) in METRICS.items():
        normal_value = busy_value if busy else idle_value
        target = abnormal_values.get(metric, normal_value)
        value = client[metric] + 0.3 * (target - client[metric]) + lab.rng.gauss(0, noise)
        client[metric] = round(max(value, 0.0), 2)


def metrics_message(client: Client) -> str:
    return (
        f"INFO agent: gpu={client['gpu_temp_c']:.1f}C cpu={client['cpu_temp_c']:.1f}C "
        f"disk={client['disk_used_pct']:.1f}% ram={client['ram_used_pct']:.1f}% "
        f"latency={client['latency_ms']:.1f}ms loss={client['packet_loss_pct']:.2f}%"
    )
