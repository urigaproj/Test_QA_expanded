import math
import time
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

from Ammeters.client import AmmeterError


def _require_positive(name: str, value) -> None:
    is_number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if not is_number or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive number, got {value!r}")


@dataclass(frozen=True)
class SamplingPlan:
    """When to sample: `measurements_count` readings, 1 / `sampling_frequency_hz` seconds apart."""
    measurements_count: int
    total_duration_seconds: float
    sampling_frequency_hz: float

    @classmethod
    def create(
        cls,
        measurements_count: Optional[int] = None,
        total_duration_seconds: Optional[float] = None,
        sampling_frequency_hz: Optional[float] = None,
    ) -> "SamplingPlan":
        """
        Build a plan from any two of the parameters; the third is derived.
        If all three are given they must agree with each other.
        """
        given = {
            "measurements_count": measurements_count,
            "total_duration_seconds": total_duration_seconds,
            "sampling_frequency_hz": sampling_frequency_hz,
        }
        given = {name: value for name, value in given.items() if value is not None}
        if len(given) < 2:
            raise ValueError(
                "Sampling needs at least two of: measurements_count, "
                f"total_duration_seconds, sampling_frequency_hz (got: {', '.join(given) or 'none'})"
            )
        for name, value in given.items():
            _require_positive(name, value)
        if measurements_count is not None and not isinstance(measurements_count, int):
            raise ValueError(f"measurements_count must be a whole number, got {measurements_count!r}")

        if total_duration_seconds is None:
            return cls(measurements_count, measurements_count / sampling_frequency_hz, sampling_frequency_hz)
        if sampling_frequency_hz is None:
            return cls(measurements_count, total_duration_seconds, measurements_count / total_duration_seconds)

        # Samples are taken at 0, 1/f, 2/f, ... for as long as the time is within the duration.
        # The small tolerance absorbs floating point error, e.g. 0.7 * 10 = 7.000000000000001.
        expected_count = max(1, math.ceil(total_duration_seconds * sampling_frequency_hz - 1e-9))
        if measurements_count is not None and measurements_count != expected_count:
            raise ValueError(
                f"Conflicting sampling settings: {total_duration_seconds} s at {sampling_frequency_hz} Hz "
                f"gives {expected_count} measurements, not {measurements_count}"
            )
        return cls(expected_count, total_duration_seconds, sampling_frequency_hz)


def collect_samples(read: Callable[[], float], plan: SamplingPlan) -> List[Dict]:
    """
    Call `read` according to the plan. A failed reading is recorded and sampling continues.

    Every sample is scheduled relative to the start of the run, not to the previous sample,
    so delays do not accumulate.
    """
    samples = []
    start = time.perf_counter()
    for index in range(plan.measurements_count):
        scheduled = index / plan.sampling_frequency_hz
        delay = scheduled - (time.perf_counter() - start)
        if delay > 0:
            time.sleep(delay)

        sample = {
            "index": index,
            "scheduled_seconds": scheduled,
            "actual_seconds": time.perf_counter() - start,
            "current_amperes": None,
            "error": None,
        }
        try:
            sample["current_amperes"] = read()
        except AmmeterError as error:
            sample["error"] = str(error)
        samples.append(sample)
    return samples
