import json
import logging
import os
import re
from pathlib import Path
from typing import Dict, List, Optional

from .result_analyzer import METRICS

REQUIRED_KEYS = {"run_id", "ammeter_type", "status", "metadata", "statistics", "samples", "error_count"}


class ArchiveError(Exception):
    """An archived result could not be saved, found, read or compared."""


class ResultArchive:
    """Stores every test run as one JSON file, named after its run ID."""

    def __init__(self, directory):
        self.directory = Path(directory)

    def save(self, result: Dict) -> Path:
        path = self._path(result["run_id"])
        temporary_path = path.with_suffix(".tmp")
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            # Write to a temporary file first, so an interruption never leaves a half-written result.
            temporary_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
            os.replace(temporary_path, path)
        except OSError as error:
            raise ArchiveError(f"Cannot save run {result['run_id']}: {error}") from error
        return path

    def load(self, run_id: str) -> Dict:
        path = self._path(run_id)
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise ArchiveError(f"Run not found: {run_id}") from None
        except (OSError, ValueError) as error:
            raise ArchiveError(f"Cannot read run {run_id}: {error}") from error
        if not isinstance(result, dict) or not REQUIRED_KEYS <= result.keys():
            raise ArchiveError(f"Run {run_id} is not a valid test result")
        return result

    def list_runs(self, ammeter_type: Optional[str] = None) -> List[Dict]:
        """Return the archived runs, oldest first. Unreadable files are skipped with a warning."""
        runs = []
        for path in sorted(self.directory.glob("*.json")):
            try:
                result = self.load(path.stem)
            except ArchiveError as error:
                logging.warning("Skipping archived file: %s", error)
                continue
            if ammeter_type is None or result["ammeter_type"] == ammeter_type.lower():
                runs.append(result)
        return runs

    def compare(self, run_ids: List[str]) -> List[Dict]:
        """
        Compare the statistics of several runs of the same ammeter.
        Each row holds a run's statistics and their difference from the first run.
        """
        if len(run_ids) < 2:
            raise ArchiveError("At least two runs are needed for a comparison")
        runs = [self.load(run_id) for run_id in run_ids]
        ammeter_types = sorted({run["ammeter_type"] for run in runs})
        if len(ammeter_types) > 1:
            raise ArchiveError(f"Only runs of the same ammeter can be compared, got: {', '.join(ammeter_types)}")

        baseline = runs[0]["statistics"]
        return [
            {
                "run_id": run["run_id"],
                "statistics": run["statistics"],
                "difference": {
                    metric: _difference(run["statistics"][metric], baseline[metric]) for metric in METRICS
                },
            }
            for run in runs
        ]

    def _path(self, run_id: str) -> Path:
        # Run IDs come from the command line, so they must not be able to point outside the archive.
        if not re.fullmatch(r"[\w-]+", run_id):
            raise ArchiveError(f"Invalid run ID: {run_id!r}")
        return self.directory / f"{run_id}.json"


def _difference(value: Optional[float], baseline: Optional[float]) -> Optional[float]:
    return None if value is None or baseline is None else value - baseline
