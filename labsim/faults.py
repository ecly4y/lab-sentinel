"""What each fault does to a client.

A fault is a function that looks at the client and returns two things:
- the abnormal values some metrics move towards while the fault is active;
- the messages the client writes in its log, once a minute.

"offline" has no function: the client stops reporting, so tick() just skips it.
"""

from typing import Any

Effect = tuple[dict[str, float], list[str]]


def disk_full(client: dict[str, Any]) -> Effect:
    """Old test artifacts pile up because nothing deletes them."""
    if client["disk_used_pct"] < 95:
        message = "WARN storage: artifacts folder keeps growing, last cleanup 9 days ago"
    else:
        message = "ERROR runner: cannot save artifacts: No space left on device"
    return {"disk_used_pct": 98.5}, [message]


EFFECTS = {
    "disk_full": disk_full,
}

FAULT_NAMES = ("offline", *EFFECTS)
