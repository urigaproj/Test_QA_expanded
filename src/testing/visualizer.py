from pathlib import Path
from typing import Dict, List

SERIES_COLOR = "#257de0"
FAILED_COLOR = "#ec4647"
TEXT_COLOR = "#191919"
REFERENCE_COLOR = "#666666"
GRID_COLOR = "#e4e4e4"


class PlotError(Exception):
    """A plot could not be created."""


def _draw_time_series(axes, result: Dict) -> None:
    samples = result["samples"]
    times = [sample["actual_seconds"] for sample in samples]
    # NaN leaves a gap in the line where a reading failed.
    currents = [float("nan") if sample["error"] else sample["current_amperes"] for sample in samples]
    mean = result["statistics"]["mean"]
    axes.axhline(mean, color=REFERENCE_COLOR, linewidth=1.5, linestyle=(0, (6, 4)), label=f"Mean {mean:.4g} A")
    axes.plot(times, currents, color=SERIES_COLOR, linewidth=2, marker="o", markersize=6,
              markeredgecolor="white", label="Reading")

    failed_times = [sample["actual_seconds"] for sample in samples if sample["error"]]
    if failed_times:
        # Failed readings have no value, so they are marked along the bottom edge.
        axes.plot(failed_times, [0.03] * len(failed_times), transform=axes.get_xaxis_transform(),
                  color=FAILED_COLOR, linestyle="none", marker="x", markersize=8, markeredgewidth=2,
                  label="Failed reading")
    axes.set_title("Current over time")
    axes.set_xlabel("Time since start [s]")
    axes.set_ylabel("Current [A]")


def _draw_histogram(axes, result: Dict) -> None:
    currents = [sample["current_amperes"] for sample in result["samples"] if sample["error"] is None]
    axes.hist(currents, bins="auto", color=SERIES_COLOR, edgecolor="white", linewidth=2)
    for metric, linestyle in (("mean", (0, (6, 4))), ("median", (0, (1, 2)))):
        value = result["statistics"][metric]
        axes.axvline(value, color=TEXT_COLOR, linewidth=1.5, linestyle=linestyle,
                     label=f"{metric.capitalize()} {value:.4g} A")
    axes.yaxis.get_major_locator().set_params(integer=True)
    axes.set_title("Distribution of readings")
    axes.set_xlabel("Current [A]")
    axes.set_ylabel("Number of readings")


# To add a plot type, write a function that draws it and register it here.
PLOT_TYPES = {
    "time_series": _draw_time_series,
    "histogram": _draw_histogram,
}


def validate_plot_types(plot_types: List[str]) -> None:
    """Raise ValueError unless the list holds at least one plot type and all of them are known."""
    if not isinstance(plot_types, list) or not plot_types:
        raise ValueError("analysis.visualization.plot_types must be a list with at least one plot type")
    unknown = [str(plot_type) for plot_type in plot_types if plot_type not in PLOT_TYPES]
    if unknown:
        raise ValueError(f"Unknown plot type {', '.join(unknown)}, expected one of: {', '.join(PLOT_TYPES)}")


def create_plot(result: Dict, plot_types: List[str], directory: Path) -> Path:
    """Draw the plot types side by side in one PNG file, named after the run ID, and return its path."""
    validate_plot_types(plot_types)
    if result["error_count"] == len(result["samples"]):
        raise PlotError("the run has no valid readings")
    try:
        # Imported here, so that everything except plotting works without matplotlib.
        # Using Figure directly instead of pyplot means that no display is needed.
        from matplotlib.figure import Figure
    except ImportError as error:
        raise PlotError(f"matplotlib is not available: {error}") from error

    figure = Figure(figsize=(6.5 * len(plot_types), 4.8), layout="constrained")
    figure.suptitle(f"{result['ammeter_type'].upper()} ammeter - {result['run_id']}", color=TEXT_COLOR)
    for axes, plot_type in zip(figure.subplots(1, len(plot_types), squeeze=False)[0], plot_types):
        PLOT_TYPES[plot_type](axes, result)
        axes.set_axisbelow(True)
        axes.grid(axis="y", color=GRID_COLOR, linewidth=1)
        axes.spines[["top", "right"]].set_visible(False)
        # Below the panel, so that the legend never covers the data.
        axes.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncols=3, frameon=False)

    path = Path(directory) / f"{result['run_id']}.png"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(path, dpi=120)
    except OSError as error:
        raise PlotError(f"cannot write {path}: {error}") from error
    return path
