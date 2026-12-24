"""For each fault: break a client on purpose and check that the monitor finds it."""

from datetime import datetime, timezone
from pathlib import Path

import yaml

from labmon import rules
from labsim import simulator

CONFIG = yaml.safe_load(Path("config.yaml").read_text(encoding="utf-8"))
START = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)


def problems_after(fault: str, ticks: int) -> list[tuple[str, str]]:
    """Run a healthy lab, break client-03, wait, and return what the monitor finds."""
    lab = simulator.create_lab(START, seed=1)
    for _ in range(30):
        simulator.tick(lab)
    simulator.start_fault(lab, "client-03", fault)
    for _ in range(ticks):
        simulator.tick(lab)
    anomalies = rules.find_anomalies(simulator.snapshot(lab), CONFIG)
    return [(anomaly["client"], anomaly["type"]) for anomaly in anomalies]


def test_healthy_lab_has_no_anomalies():
    lab = simulator.create_lab(START, seed=1)
    for _ in range(1000):
        simulator.tick(lab)
        assert rules.find_anomalies(simulator.snapshot(lab), CONFIG) == []


def test_disk_full_is_found():
    assert problems_after("disk_full", ticks=12) == [("client-03", "disk_full")]


def test_gpu_overheat_is_found():
    assert problems_after("gpu_overheat", ticks=12) == [("client-03", "gpu_overheat")]
