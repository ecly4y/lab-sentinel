"""Command line of the monitor: python -m labmon check"""

import argparse
import json
from pathlib import Path

import yaml

from labmon import rules

CLIENTS_FILE = Path("state/clients.json")
CONFIG_FILE = Path("config.yaml")


def check(as_json: bool) -> None:
    """Look at the lab once and print the anomalies."""
    if not CLIENTS_FILE.exists():
        raise SystemExit("No lab found. Start it first: python -m labsim run")
    snapshot = json.loads(CLIENTS_FILE.read_text(encoding="utf-8"))
    config = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    anomalies = rules.find_anomalies(snapshot, config)

    if as_json:
        print(json.dumps(anomalies, indent=2))
    elif not anomalies:
        print("No anomalies.")
    else:
        for a in anomalies:
            print(f"{a['client']}  {a['type']} ({a['severity']}): {a['evidence']}, since {a['since']}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="labmon", description="Monitor of the test lab")
    commands = parser.add_subparsers(dest="command", required=True)
    check_parser = commands.add_parser("check", help="look for anomalies once")
    check_parser.add_argument("--json", action="store_true", help="print JSON for other programs")

    args = parser.parse_args()
    if args.command == "check":
        check(args.json)


if __name__ == "__main__":
    main()
