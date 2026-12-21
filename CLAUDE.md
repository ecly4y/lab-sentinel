# Lab Sentinel: working rules

- Python 3.11+, only PyYAML and pytest. CLIs use argparse, state is JSON files.
- Simple, commented code with type annotations. No class without a clear need.
- One commit per step, and every design decision goes in NOTES.md.
- The author must be able to explain every line: after each step, explain what was
  written and why, and leave them parts to write.
- The lab is simulated and generic: no references to real companies' internal systems.
- The monitor (`labmon`) and the skill never read the simulator's ground truth
  (active faults, `state/events.jsonl`). Only the evaluation script does.

## Roadmap

1. Simulator: 6 clients, faults offline, disk_full, gpu_overheat.
2. Detector: rules, z-score, one pytest per fault.
3. Actions, policy enforced by code, `infra-monitor` skill, first report.
4. Faults hung_job, driver_error, flaky_network with tests, 8 clients.
5. Evaluation (rules vs agent), README.
