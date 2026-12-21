"""Command line of the simulator: python -m labsim run"""

import argparse
import time
from datetime import datetime, timezone

from labsim import simulator, storage


def run(speed: float, max_ticks: int | None, seed: int | None) -> None:
    """Advance the lab until Ctrl+C, or for max_ticks ticks."""
    storage.reset_state(storage.STATE_DIR)
    lab = simulator.create_lab(datetime.now(timezone.utc), seed)
    while max_ticks is None or lab.ticks < max_ticks:
        logs = simulator.tick(lab)
        for client_name, lines in logs.items():
            storage.append_log(storage.STATE_DIR, client_name, lines)
        storage.write_json(storage.STATE_DIR / "clients.json", lab.clients)
        print_summary(lab)
        time.sleep(simulator.TICK_SECONDS / speed)


def print_summary(lab: simulator.Lab) -> None:
    clients = lab.clients.values()
    running = sum(client["job"]["status"] == "running" for client in clients)
    hottest = max(clients, key=lambda client: client["gpu_temp_c"])
    print(
        f"{lab.now:%H:%M:%S} tick {lab.ticks}: {running}/{len(clients)} clients busy, "
        f"hottest GPU {hottest['name']} at {hottest['gpu_temp_c']:.1f} C",
        flush=True,
    )


def positive_float(text: str) -> float:
    value = float(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("must be greater than 0")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(prog="labsim", description="Simulated GPU test lab")
    commands = parser.add_subparsers(dest="command", required=True)

    run_parser = commands.add_parser("run", help="run the simulator")
    run_parser.add_argument("--speed", type=positive_float, default=1.0,
                            help="simulated seconds per real second (default 1)")
    run_parser.add_argument("--ticks", type=int, help="stop after this many ticks")
    run_parser.add_argument("--seed", type=int, help="repeat the same random choices")

    args = parser.parse_args()
    if args.command == "run":
        try:
            run(args.speed, args.ticks, args.seed)
        except KeyboardInterrupt:
            print("\nSimulator stopped.")


if __name__ == "__main__":
    main()
