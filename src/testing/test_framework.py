import platform
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from Ammeters.client import read_current

from ..utils.config import load_config
from ..utils.logger import TestLogger
from .consistency import evaluate_consistency, validate_limits
from .result_analyzer import analyze
from .result_archive import ResultArchive
from .sampler import SamplingPlan, collect_samples
from .visualizer import create_plot, validate_plot_types

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def validate_ammeters(ammeters: Dict[str, Dict]) -> None:
    """Raise ValueError unless there is at least one ammeter and all of them have usable settings."""
    if not isinstance(ammeters, dict) or not ammeters:
        raise ValueError("The config file must define at least one ammeter under `ammeters`")
    names_by_port = {}
    for name, settings in ammeters.items():
        # The name becomes part of the run ID, which is also a file name.
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9_-]+", name):
            raise ValueError(f"Invalid ammeter name {name!r}: use only lowercase letters, digits, '_' and '-'")
        if not isinstance(settings, dict):
            raise ValueError(f"Ammeter {name!r} needs a port and a command")
        port, command = settings.get("port"), settings.get("command")
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError(f"Ammeter {name!r} needs a port from 1 to 65535, got {port!r}")
        if not isinstance(command, str) or not command:
            raise ValueError(f"Ammeter {name!r} needs a command, got {command!r}")
        if port in names_by_port:
            raise ValueError(f"Ammeters {names_by_port[port]!r} and {name!r} use the same port {port}")
        names_by_port[port] = name


class AmmeterTestFramework:
    """
    Single interface for testing every ammeter defined in the configuration.
    An ammeter is added or removed under `ammeters` in the config file.
    """

    def __init__(self, config_path: str = "config/config.yaml"):
        # Relative paths are resolved from the project root, so the working directory does not matter.
        self.config = load_config(str(PROJECT_ROOT / config_path)) or {}
        validate_ammeters(self.config.get("ammeters"))
        results_dir = PROJECT_ROOT / self.config["result_management"]["directory"]
        self.log_dir = results_dir / "logs"
        self.plot_dir = results_dir / "plots"
        self.archive = ResultArchive(results_dir / "runs")

    @property
    def ammeter_types(self) -> List[str]:
        return list(self.config["ammeters"])

    def create_sampling_plan(
        self,
        measurements_count: Optional[int] = None,
        total_duration_seconds: Optional[float] = None,
        sampling_frequency_hz: Optional[float] = None,
    ) -> SamplingPlan:
        """Use the given sampling settings, or those of the config file if none are given."""
        settings = {
            "measurements_count": measurements_count,
            "total_duration_seconds": total_duration_seconds,
            "sampling_frequency_hz": sampling_frequency_hz,
        }
        if all(value is None for value in settings.values()):
            settings = self.config["testing"]["sampling"]
        return SamplingPlan.create(**settings)

    def run_test(self, ammeter_type: str, plan: Optional[SamplingPlan] = None) -> Dict:
        """
        Sample one ammeter, analyze the readings, archive the result and return it.
        Failed readings are part of the result; they do not raise an exception.
        """
        ammeter_type = ammeter_type.lower()
        if ammeter_type not in self.ammeter_types:
            raise ValueError(f"Unknown ammeter {ammeter_type!r}, expected one of: {', '.join(self.ammeter_types)}")
        ammeter = self.config["ammeters"][ammeter_type]
        plan = plan or self.create_sampling_plan()
        limits = self.config["analysis"]["consistency"]
        validate_limits(limits)

        started_at = datetime.now(timezone.utc)
        run_id = f"{started_at:%Y%m%dT%H%M%SZ}_{ammeter_type}_{uuid.uuid4().hex[:8]}"
        logger = TestLogger(run_id, str(self.log_dir))
        try:
            logger.info(f"Testing {ammeter_type} on port {ammeter['port']}: {plan}")
            samples = collect_samples(
                lambda: read_current(ammeter["port"], ammeter["command"].encode("utf-8")), plan
            )
            for sample in samples:
                if sample["error"]:
                    logger.error(f"Sample {sample['index']}: {sample['error']}")
                else:
                    logger.debug(f"Sample {sample['index']}: {sample['current_amperes']} A")

            values = [sample["current_amperes"] for sample in samples if sample["error"] is None]
            result = {
                "run_id": run_id,
                "ammeter_type": ammeter_type,
                "status": self._status(len(values), len(samples)),
                "metadata": {
                    "started_at": started_at.isoformat(),
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                    "port": ammeter["port"],
                    "command": ammeter["command"],
                    "sampling": vars(plan).copy(),
                    "python_version": platform.python_version(),
                    "operating_system": platform.platform(),
                },
                "statistics": analyze(values),
                "consistency": evaluate_consistency(samples, plan.sampling_frequency_hz, limits),
                "error_count": len(samples) - len(values),
                "samples": samples,
            }
            path = self.archive.save(result)
            logger.info(f"Run {result['status']}, saved to {path}")
            return result
        finally:
            logger.close()

    @property
    def visualization_enabled(self) -> bool:
        """Whether plots are wanted after a run. Invalid plot settings raise a ValueError."""
        settings = self.config["analysis"]["visualization"]
        if settings["enabled"]:
            validate_plot_types(settings["plot_types"])
        return bool(settings["enabled"])

    def create_plot(self, result: Dict) -> Path:
        """Plot a new or archived result. Raises PlotError if that is not possible."""
        return create_plot(result, self.config["analysis"]["visualization"]["plot_types"], self.plot_dir)

    @staticmethod
    def _status(valid_count: int, total_count: int) -> str:
        if valid_count == total_count:
            return "completed"
        return "partial" if valid_count else "failed"
