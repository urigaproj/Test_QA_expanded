import statistics
from typing import Dict, List, Optional

METRICS = ("mean", "median", "standard_deviation", "minimum", "maximum")


def analyze(values: List[float]) -> Dict[str, Optional[float]]:
    """
    Calculate the statistical metrics of the measured currents.
    A metric that cannot be calculated is None: all of them without values,
    and the (sample) standard deviation with a single value.
    """
    if not values:
        return dict.fromkeys(METRICS)
    return {
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
        "standard_deviation": statistics.stdev(values) if len(values) > 1 else None,
        "minimum": min(values),
        "maximum": max(values),
    }
