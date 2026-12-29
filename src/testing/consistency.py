import statistics
from typing import Dict, List

# Every check has a limit in the config file, under `analysis.consistency`.
MAX_CHECKS = ("max_variation", "max_timing_delay")
MIN_CHECKS = ("min_valid_readings",)


def evaluate_consistency(samples: List[Dict], sampling_frequency_hz: float, limits: Dict[str, float]) -> Dict:
    """
    Evaluate how steadily an ammeter performed during one run. All values are ratios (0.1 = 10 %).

    - max_variation: standard deviation of the readings relative to their mean
    - min_valid_readings: share of the readings that succeeded
    - max_timing_delay: largest delay behind schedule relative to the time between two samples

    A value that cannot be calculated is None, and its check does not pass.
    """
    currents = [sample["current_amperes"] for sample in samples if sample["error"] is None]
    mean = statistics.fmean(currents) if currents else 0
    largest_delay = max(sample["actual_seconds"] - sample["scheduled_seconds"] for sample in samples)
    values = {
        "max_variation": statistics.stdev(currents) / abs(mean) if len(currents) > 1 and mean else None,
        "min_valid_readings": len(currents) / len(samples),
        "max_timing_delay": max(0.0, largest_delay) * sampling_frequency_hz,
    }

    checks = {}
    for name, value in values.items():
        limit = limits[name]
        if value is None:
            passed = False
        else:
            passed = value >= limit if name in MIN_CHECKS else value <= limit
        checks[name] = {"value": value, "limit": limit, "passed": passed}
    is_consistent = all(check["passed"] for check in checks.values())
    return {"verdict": "consistent" if is_consistent else "inconsistent", "checks": checks}


def validate_limits(limits: Dict[str, float]) -> None:
    """Raise ValueError unless every check has a usable limit."""
    for name in MAX_CHECKS + MIN_CHECKS:
        limit = (limits or {}).get(name)
        if isinstance(limit, bool) or not isinstance(limit, (int, float)) or not limit >= 0:
            raise ValueError(f"analysis.consistency.{name} must be a number of at least 0, got {limit!r}")
