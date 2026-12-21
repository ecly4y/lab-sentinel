"""Command line of the simulator: python -m labsim run | inject"""

import argparse
import time
from datetime import datetime, timezone

from labsim import faults, simulator, storage


def run(speed: float, max_ticks: int | None, seed: int | None, fault_rate: float) -> None:
    """Advance the lab until Ctrl+C, or for max_ticks ticks."""
    storage.reset_state(storage.STATE_DIR)
    lab = simulator.create_lab(datetime.now(timezone.utc), seed)
    while max_ticks is None or lab.ticks < max_ticks:
        # Faults first, so the tick already shows their effect.
        events = [
            simulator.start_fault(lab, command["client"], command["fault"])
            for command in storage.take_commands(storage.STATE_DIR)
        ]
        events += simulator.start_random_faults(lab, fault_rate)
        for event in events:
            storage.append_event(storage.STATE_DIR, event)
            note = f" ({event['reason']})" if "reason" in event else ""
            print(f"         {event['type']}: {event['fault']} on {event['client']}{note}", flush=True)

        logs = simulator.tick(lab)
        for client_name, lines in logs.items():
            storage.append_log(storage.STATE_DIR, client_name, lines)
        # The monitor needs the simulated time to know how old a heartbeat is.
        snapshot = {"time": simulator.iso(lab.now), "clients": lab.clients}
        storage.write_json(storage.STATE_DIR / "clients.json", snapshot)
        print_summary(lab)
        time.sleep(simulator.TICK_SECONDS / speed)


def inject(client_name: str, fault: str) -> None:
    """Ask the running simulator to break a client."""
    if not (storage.STATE_DIR / "clients.json").exists():
        raise SystemExit("No lab found. Start it first: python -m labsim run")
    storage.send_command(storage.STATE_DIR, {"client": client_name, "fault": fault})
    print(f"Requested {fault} on {client_name}: the running lab applies it at the next tick.")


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


def non_negative_float(text: str) -> float:
    value = float(text)
    if value < 0:
        raise argparse.ArgumentTypeError("must be 0 or more")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(prog="labsim", description="Simulated GPU test lab")
    commands = parser.add_subparsers(dest="command", required=True)

    run_parser = commands.add_parser("run", help="run the simulator")
    run_parser.add_argument("--speed", type=positive_float, default=1.0,
                            help="simulated seconds per real second (default 1)")
    run_parser.add_argument("--ticks", type=int, help="stop after this many ticks")
    run_parser.add_argument("--seed", type=int, help="repeat the same random choices")
    run_parser.add_argument("--fault-rate", type=non_negative_float, default=0.0,
                            help="random faults per client per simulated hour (default 0)")

    inject_parser = commands.add_parser("inject", help="break a client of the running lab")
    inject_parser.add_argument("client", choices=[name for name, *_ in simulator.FLEET])
    inject_parser.add_argument("fault", choices=faults.FAULT_NAMES)

    args = parser.parse_args()
    if args.command == "run":
        try:
            run(args.speed, args.ticks, args.seed, args.fault_rate)
        except KeyboardInterrupt:
            print("\nSimulator stopped.")
    elif args.command == "inject":
        inject(args.client, args.fault)


if __name__ == "__main__":
    main()
