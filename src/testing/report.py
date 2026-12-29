from typing import Dict, List, Optional

from .result_analyzer import METRICS


def _format(value: Optional[float], sign: str = "") -> str:
    return "n/a" if value is None else f"{value:{sign}.6f}"


def _label(metric: str) -> str:
    return metric.replace("_", " ").capitalize()


def format_result(result: Dict) -> str:
    """Report of a single test run, identical in layout for every ammeter."""
    metadata = result["metadata"]
    sampling = metadata["sampling"]
    total = len(result["samples"])
    lines = [
        f"=== {result['ammeter_type'].upper()} ammeter: {result['status'].upper()} ===",
        f"{'Run ID':<20}{result['run_id']}",
        f"{'Started':<20}{metadata['started_at']}",
        f"{'Sampling':<20}{sampling['measurements_count']} measurements, "
        f"{sampling['total_duration_seconds']:g} s, {sampling['sampling_frequency_hz']:g} Hz",
        f"{'Valid readings':<20}{total - result['error_count']} of {total}",
    ]
    lines += [f"{_label(metric):<20}{_format(result['statistics'][metric])} A" for metric in METRICS]

    errors = [sample for sample in result["samples"] if sample["error"]]
    if errors:
        lines.append(f"{'First error':<20}sample {errors[0]['index']}: {errors[0]['error']}")
    return "\n".join(lines)


def format_run_list(runs: List[Dict]) -> str:
    if not runs:
        return "No archived runs."
    width = max(len(run["run_id"]) for run in runs) + 2
    lines = [f"{'Run ID':<{width}}{'Status':<11}{'Samples':>8}{'Mean [A]':>14}"]
    lines += [
        f"{run['run_id']:<{width}}{run['status']:<11}{len(run['samples']):>8}"
        f"{_format(run['statistics']['mean']):>14}"
        for run in runs
    ]
    return "\n".join(lines)


def format_comparison(rows: List[Dict]) -> str:
    """Statistics of each run in amperes, with the difference from the first run."""
    lines = []
    for position, row in enumerate(rows):
        lines.append(f"{row['run_id']}{' (baseline)' if position == 0 else ''}")
        for metric in METRICS:
            line = f"  {_label(metric):<20}{_format(row['statistics'][metric]):>14} A"
            if position > 0:
                line += f"{_format(row['difference'][metric], '+'):>16} A"
            lines.append(line)
    return "\n".join(lines)
