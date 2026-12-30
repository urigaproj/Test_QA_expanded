# Ammeter Testing Framework

A Python framework that tests three emulated ammeters (Greenlee, ENTES and CIRCUTOR) through one interface.
It samples the current, calculates statistics, evaluates how consistent the readings are, draws plots and
archives every run.

This file describes the completed exercise. The original README is kept unchanged in [README_ORG.md](README_ORG.md); its ports and commands
differ from the current code, so use the ones listed under [Ammeter emulators](#ammeter-emulators).

The fixes to the original code and the design decisions are explained in [DESIGN.md](DESIGN.md).

## Installation

Python 3.8 or newer is required. The project was developed and tested with Python 3.12 on Windows 11.

```sh
pip install -r requirements.txt
```

The code itself uses only two external libraries:

| Library | Used for |
|---|---|
| PyYAML | Reading the configuration file |
| matplotlib (3.6 or newer) | Drawing the plots |

## Quick start

Run the commands from the project folder. The emulators start automatically.

```sh
python run_ammeter_tests.py run
```

This tests all three ammeters, prints a report for each one and saves the results in the `results` folder.

To only check that the emulators respond, run `python main.py`. It requests one measurement from each ammeter.

## Commands

| Command | What it does |
|---|---|
| `run` | Test the ammeters, save the results and create the plots |
| `list` | List the archived runs |
| `show RUN_ID` | Show the report of an archived run |
| `compare RUN_ID RUN_ID ...` | Compare two or more archived runs of the same ammeter |
| `plot RUN_ID` | Create the plot of an archived run |

`python run_ammeter_tests.py --help` shows all commands and options.

### Options of `run`

| Option | Meaning |
|---|---|
| `--ammeter NAME` | Test only this ammeter from `config.yaml`, for example `greenlee` (default: all) |
| `--count N` | Number of measurements |
| `--duration SECONDS` | Total duration |
| `--frequency HZ` | Measurements per second |

Give two of `--count`, `--duration` and `--frequency`, and the third is calculated. Without them, the values in the
configuration file are used.

### Examples

```sh
# 5 seconds at 20 measurements per second, ENTES only
python run_ammeter_tests.py run --ammeter entes --duration 5 --frequency 20

# 50 measurements at 100 Hz on all ammeters
python run_ammeter_tests.py run --count 50 --frequency 100

# Look at the sample results in this repository
python run_ammeter_tests.py list
python run_ammeter_tests.py show 20261229T165857Z_greenlee_c31a27ab
```

### Exit codes of `run`

| Code | Meaning |
|---|---|
| 0 | All readings of all tested ammeters succeeded |
| 1 | At least one reading failed |
| 2 | The test could not be carried out, for example because of an invalid option |

## Configuration

The settings are in `config/config.yaml`:

| Section | Content |
|---|---|
| `testing.sampling` | Duration and frequency. The number of measurements is calculated from them. |
| `ammeters` | Name, port, command and emulator of each ammeter |
| `analysis.visualization` | Turns the plots on or off and selects the plot types: `time_series`, `histogram` |
| `analysis.consistency` | Limits of the consistency checks |
| `result_management` | Folder for the results |

### Adding or removing an ammeter

Only `config.yaml` has to be changed. To remove an ammeter, delete its entry or comment it out. To add one, add an entry.
For example, this adds a second Greenlee ammeter:

```yaml
ammeters:
  greenlee_2:
    port: 5004
    command: "MEASURE_GREENLEE"
    emulator: "run_greenlee_emulator"
```

- The name must be unique and use only lowercase letters, digits, `_` and `-`. Every ammeter needs its own port.
- `emulator` is the function in `src/testing/emulators.py` that starts the emulator. Leave it out if the ammeter is already
  running.
- A completely new type of emulator first needs its own class in `Ammeters/`, based on `AmmeterEmulatorBase`, and a
  function in `src/testing/emulators.py` that starts it.

`main.py` is a separate, simple check. It always uses the three original ammeters and does not read `config.yaml`.

## Results

Every run gets a unique ID made of the UTC start time, the ammeter and a random part, for example
`20261229T165857Z_greenlee_c31a27ab`. Its files are stored under that ID:

| Folder | Content |
|---|---|
| `results/runs` | JSON file with metadata, statistics, consistency checks and all readings |
| `results/plots` | PNG file with the readings over time and their distribution |
| `results/logs` | Log file of the run, and `emulators.log` with the output of the emulators |

New results are ignored by Git. The sample results below were added on purpose.

### Status of a run

- `completed`: all readings succeeded
- `partial`: some readings failed; the statistics use the successful ones
- `failed`: all readings failed

### Consistency checks

A run is `consistent` if it passes all three checks. The verdict does not change the status or the exit code.

| Check | Calculation | Default limit |
|---|---|---|
| Variation | Standard deviation / mean | at most 30 % |
| Valid readings | Valid readings / all readings | at least 95 % |
| Timing delay | Largest delay / time between two samples | at most 10 % |

## Sample test results

Results of `python run_ammeter_tests.py run` on 29 December 2026, with 20 measurements per ammeter
(2 seconds at 10 Hz):

| | Greenlee | ENTES | CIRCUTOR |
|---|---|---|---|
| Status | completed | completed | completed |
| Valid readings | 20 of 20 | 20 of 20 | 20 of 20 |
| Mean [A] | 0.235405 | 51.629851 | 0.037152 |
| Median [A] | 0.140856 | 48.009569 | 0.038373 |
| Standard deviation [A] | 0.295792 | 17.580221 | 0.016314 |
| Minimum [A] | 0.035674 | 19.713052 | 0.009226 |
| Maximum [A] | 1.246680 | 82.399047 | 0.062937 |
| Variation | 125.7 % | 34.1 % | 43.9 % |
| Largest timing delay | 1.0 % | 1.0 % | 1.0 % |
| Consistency | inconsistent | inconsistent | inconsistent |

All readings succeeded and were taken on time. The ammeters are rated inconsistent only because of their variation.
This is expected: the emulators calculate every reading from new random values, so the readings do not describe one
steady current. For the same reason, the results of the three ammeters cannot be compared with each other.

### Greenlee

![Greenlee readings over time and their distribution](results/plots/20261229T165857Z_greenlee_c31a27ab.png)

### ENTES

![ENTES readings over time and their distribution](results/plots/20261229T165859Z_entes_29fa019d.png)

### CIRCUTOR

![CIRCUTOR readings over time and their distribution](results/plots/20261229T165902Z_circutor_1754b1e1.png)

## Ammeter emulators

Each emulator runs in its own thread and answers measurement requests over a local TCP connection.

| Ammeter | Port | Command | Measurement method |
|---|---|---|---|
| Greenlee | 5001 | `MEASURE_GREENLEE` | Ohm's law, I = V / R, with 1 V - 10 V and 0.1 Ω - 100 Ω |
| ENTES | 5002 | `MEASURE_ENTES` | Hall effect, I = B * K, with 0.01 T - 0.1 T and a calibration factor of 500 - 2000 |
| CIRCUTOR | 5003 | `MEASURE_CIRCUTOR` | Rogowski coil integration, I = ∫V dt, with 10 samples of 0.1 V - 1.0 V and a time step of 0.001 s - 0.01 s |

## Project structure

```text
run_ammeter_tests.py        Command line of the testing framework
main.py                     Starts the emulators and requests one measurement from each
config/config.yaml          Settings
Ammeters/
  base_ammeter.py           Base class of the emulators
  Greenlee_Ammeter.py       Greenlee emulator
  Entes_Ammeter.py          ENTES emulator
  Circutor_Ammeter.py       CIRCUTOR emulator
  client.py                 Requests measurements from an ammeter
src/testing/
  test_framework.py         AmmeterTestFramework: the interface for testing any ammeter
  emulators.py              Functions that start the emulators
  sampler.py                Sampling plan and timing
  result_analyzer.py        Statistics
  consistency.py            Consistency checks
  visualizer.py             Plots
  result_archive.py         Saves, loads, lists and compares runs
  report.py                 Text reports
.github/workflows/
  cross-platform.yml        Runs the project on Linux, Windows and macOS
src/utils/
  config.py                 Loads the configuration
  logger.py                 Log file of a run
  Utils.py                  Random numbers for the emulators
examples/run_tests.py       Example from the original exercise, not used
DESIGN.md                   Fixes to the original code and design decisions
README_ORG.md               README of the original exercise
Exam/                       Exercise description
results/                    Test results
```
