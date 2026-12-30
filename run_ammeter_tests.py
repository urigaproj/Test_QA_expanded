"""
Test ammeters and manage the archived results.

commands and their options:
  run                     test the ammeters, save the results and create the plots
    --ammeter NAME        test only this ammeter from config/config.yaml (default: all)
    --count N             number of measurements
    --duration SECONDS    total duration in seconds
    --frequency HZ        measurements per second
                          Give two of these three and the third is calculated,
                          or none of them to use the values in config/config.yaml.
  list                    list the archived runs
    --ammeter NAME        list only the runs of this ammeter
  show RUN_ID             show the report of an archived run
  compare RUN_ID RUN_ID   compare two or more archived runs of the same ammeter
  plot RUN_ID             create the plot of an archived run

examples:
  python run_ammeter_tests.py run
  python run_ammeter_tests.py run --ammeter entes --duration 5 --frequency 20
  python run_ammeter_tests.py list --ammeter greenlee
"""
import argparse
import inspect
import socket
import sys
import threading
import time
from contextlib import redirect_stdout
from typing import Callable, Optional

import yaml

from src.testing import emulators
from src.testing.report import format_comparison, format_result, format_run_list
from src.testing.result_archive import ArchiveError
from src.testing.test_framework import AmmeterTestFramework
from src.testing.visualizer import PlotError

STARTUP_TIMEOUT_SECONDS = 10


def is_listening(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("localhost", port)) == 0


def get_emulator(ammeter_name: str, function_name: Optional[str]) -> Optional[Callable[[int], None]]:
    """Return the function that starts the emulator, or None if the ammeter has no emulator."""
    if function_name is None:
        return None
    function = getattr(emulators, str(function_name), None)
    if not inspect.isfunction(function):
        raise ValueError(f"Unknown emulator {function_name!r} of ammeter {ammeter_name!r}: "
                         "there is no such function in src/testing/emulators.py")
    return function


def start_emulator(ammeter_name: str, port: int, run_emulator: Optional[Callable[[int], None]]) -> None:
    """Start the emulator of an ammeter and wait until it accepts connections."""
    if run_emulator is None:
        return  # No emulator for this ammeter: it is expected to be running already.
    if is_listening(port):
        print(f"Port {port} is already in use; testing the {ammeter_name} ammeter that is listening there.",
              file=sys.stderr)
        return
    threading.Thread(target=run_emulator, args=(port,), daemon=True).start()
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while not is_listening(port):
        if time.monotonic() > deadline:
            raise RuntimeError(f"The {ammeter_name} emulator did not start on port {port}")
        time.sleep(0.05)


def run_tests(framework: AmmeterTestFramework, args: argparse.Namespace) -> int:
    plan = framework.create_sampling_plan(args.count, args.duration, args.frequency)
    ammeter_names = [args.ammeter] if args.ammeter else framework.ammeter_names
    plots_wanted = framework.visualization_enabled
    ammeters = framework.config["ammeters"]
    # Look up all emulators first, so that a wrong setting is reported before any sampling.
    emulator_functions = {name: get_emulator(name, ammeters[name].get("emulator")) for name in ammeter_names}

    # The emulators print every request. Keep that in a file, so that the reports stay readable.
    framework.log_dir.mkdir(parents=True, exist_ok=True)
    results = []
    with open(framework.log_dir / "emulators.log", "a", encoding="utf-8") as emulator_log:
        with redirect_stdout(emulator_log):
            for ammeter_name in ammeter_names:
                start_emulator(ammeter_name, ammeters[ammeter_name]["port"], emulator_functions[ammeter_name])
                print(f"Testing {ammeter_name}...", file=sys.stderr)
                results.append(framework.run_test(ammeter_name, plan))

    print("\n\n".join(format_result(result) for result in results))
    if plots_wanted:
        print("\nPlots:")
        for result in results:
            try:
                print(f"  {framework.create_plot(result)}")
            except PlotError as error:
                print(f"  No plot for {result['run_id']}: {error}")
    return 0 if all(result["status"] == "completed" for result in results) else 1


def parse_arguments(ammeter_names) -> argparse.Namespace:
    # The description at the top of this file is also the --help text.
    parser = argparse.ArgumentParser(
        usage="%(prog)s [-h] COMMAND [options]",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(
        dest="action", required=True, prog=parser.prog, metavar="COMMAND", help=argparse.SUPPRESS
    )

    run = commands.add_parser("run", help="test one ammeter, or all of them")
    run.add_argument("--ammeter", choices=ammeter_names, help="test only this ammeter (default: all)")
    sampling = run.add_argument_group("sampling", "Give two of these, or none to use the config file.")
    sampling.add_argument("--count", type=int, help="number of measurements")
    sampling.add_argument("--duration", type=float, help="total duration in seconds")
    sampling.add_argument("--frequency", type=float, help="sampling frequency in Hz")

    list_runs = commands.add_parser("list", help="list the archived runs")
    list_runs.add_argument("--ammeter", choices=ammeter_names, help="list only the runs of this ammeter")

    show = commands.add_parser("show", help="show an archived run")
    show.add_argument("run_id")

    compare = commands.add_parser("compare", help="compare archived runs of the same ammeter")
    compare.add_argument("run_ids", nargs="+", metavar="run_id")

    plot = commands.add_parser("plot", help="plot an archived run")
    plot.add_argument("run_id")

    if len(sys.argv) == 1:
        parser.print_help(sys.stderr)
        parser.exit(2)
    return parser.parse_args()


def main() -> int:
    try:
        framework = AmmeterTestFramework()
        args = parse_arguments(framework.ammeter_names)
        if args.action == "run":
            return run_tests(framework, args)
        if args.action == "list":
            print(format_run_list(framework.archive.list_runs(args.ammeter)))
        elif args.action == "show":
            print(format_result(framework.archive.load(args.run_id)))
        elif args.action == "plot":
            print(framework.create_plot(framework.archive.load(args.run_id)))
        else:
            print(format_comparison(framework.archive.compare(args.run_ids)))
        return 0
    except (ValueError, RuntimeError, OSError, yaml.YAMLError, ArchiveError, PlotError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
