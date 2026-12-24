# Lab Sentinel

A simulated GPU test lab that breaks on purpose, and a monitor that finds the
faults and repairs them within a policy enforced by code.

Work in progress: the full README arrives with the evaluation results.

## Setup

Python 3.11 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Try it

Start the lab, ten times faster than real time:

```bash
python3 -m labsim run --speed 10
```

From a second terminal, break a client and watch its log:

```bash
python3 -m labsim inject client-03 disk_full
```

```bash
tail -f state/logs/client-03.log
```

Ask the monitor what is wrong (add `--json` for the version other programs read):

```bash
python3 -m labmon check
```

Run the tests:

```bash
pytest
```
