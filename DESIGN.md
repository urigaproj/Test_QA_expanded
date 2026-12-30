# Design Document

This document explains the errors that were fixed in the original code and the main design decisions.
Installation, usage and sample results are in [README.md](README.md).

## 1. Scope

| Part of the exercise | Status |
|---|---|
| Make `main.py` return data from the ammeters | Done |
| 1. Unified measurement API | Done |
| 2. Measurement sampling | Done |
| 3. Result analysis | Done |
| 3. Bonus: visualization and performance consistency | Done |
| 4. Result management | Done |
| 5. Bonus: accuracy assessment across ammeter types | Not implemented |
| Bonus: error simulation, advanced visualization | Not implemented |

## 2. Fixes to the original code

### 2.1 `main.py` returned no data

**Problem:** The three measurement requests in `main.py` were commented out. Enabling them was not enough: every
request printed `No data received.` An emulator only answers if the request is exactly the command it expects,
and `main.py` sent a shorter one:

| Ammeter | Sent by `main.py` | Expected by the original emulator |
|---|---|---|
| Greenlee | `MEASURE_GREENLEE` | `MEASURE_GREENLEE -get_measurement` |
| ENTES | `MEASURE_ENTES` | `MEASURE_ENTES -get_data` |
| CIRCUTOR | `MEASURE_CIRCUTOR` | `MEASURE_CIRCUTOR -get_measurement -current` |

The CIRCUTOR command was also wrong in the original README and `config.yaml`, where `-current` was missing.

**Fix:**
- `main.py`: enabled the three requests.
- `Greenlee_Ammeter.py`, `Entes_Ammeter.py`, `Circutor_Ammeter.py`: shortened the expected commands to the ones that
  `main.py` sends. Each ammeter has only one command, so the extra arguments carried no information.

### 2.2 Ports in the documentation and configuration did not match the code

**Problem:** `main.py` starts the emulators on ports 5001, 5002 and 5003. The original README and `config.yaml` listed
5000, 5001 and 5002, so a client using them would contact the wrong ammeter or none.

**Fix:** The ports in `main.py` were kept, and `config.yaml` and the README were corrected. The ammeter section of
`config.yaml`, which was commented out, is now enabled because the framework reads the ports and commands from it.

### 2.3 `test_framework.py` could not be imported

**Problem:** `Dict` was used without being imported, so the import failed with
`NameError: name 'Dict' is not defined`.

**Fix:** Added the missing import. The empty `run_test` method was then implemented.

### 2.4 The logger wrote nothing

**Problem:** `logger.py` prepared a log file name but never connected the file to the logger. No log file was created.

**Fix:** Added the file handler, message format and log level. The log folder can now be chosen, and `close()` releases
the file after each run.

### 2.5 The client could not be used for tests

**Problem:** This was a limitation, not an error. `request_current_from_ammeter` in `client.py` only prints the
measurement, has no timeout and does not handle connection errors.

**Fix:** Added `read_current`, which returns the value as a number and raises `AmmeterError` if a reading fails.
The original function is unchanged and still used by `main.py`.

### 2.6 Restarting the emulators on Linux and macOS

**Problem:** Linux and macOS keep a port reserved for a while after it was used, so starting the emulators again right
after a run could fail. The comment in `main.py` about problems restarting the servers points to this.

**Fix:** `base_ammeter.py` sets the socket option `SO_REUSEADDR` on these systems. Windows does not need it.

### 2.7 matplotlib version

**Problem:** `requirements.txt` allowed matplotlib 3.4, but the plots use features added in version 3.6.

**Fix:** Raised the minimum version to 3.6.

### Left unchanged

`examples/run_tests.py` does not work, because it calls `run_test()` without an ammeter. The original README says not to
use it, so it was left as it is. `run_ammeter_tests.py` replaces it.

## 3. Design decisions

### Structure

Each module has one task:

```text
run_ammeter_tests.py            command line, starts the emulators
  emulators.py                  functions that start the emulators
  test_framework.py             runs a test from start to finish
    client.py                   gets one reading
    sampler.py                  decides when to read
    result_analyzer.py          statistics
    consistency.py              consistency checks
    result_archive.py           saves, loads and compares runs
    visualizer.py               plots
  report.py                     text output
```

The framework does not start the emulators itself; the command line does. It only needs a port and a command, so it
does not depend on the emulators.

### Ammeters are defined in the configuration

Ammeters are added and removed only in `config.yaml`. Each entry has a name, port and command, and optionally the function
that starts its emulator, for example `run_greenlee_emulator`. These functions are in `src/testing/emulators.py`. They get
the port from the configuration, so one function can start several ammeters of the same type. Only a new type of emulator
needs Python code: a class with its measurement formula and a function that starts it.

The settings are checked before the test starts. For example, two ammeters with the same port are rejected, because the
second one would otherwise be tested against the emulator of the first.

### Unified measurement API

All ammeters are tested with `AmmeterTestFramework.run_test(ammeter_type)` and return a result with the same structure.
The differences between them are only in `config.yaml`. An added ammeter must use the same protocol as the emulators.

### Sampling

- **Duration and frequency are configured, and the count is calculated**, so the settings cannot contradict each other.
  On the command line, any two of the three can be given. Conflicting values are rejected with a clear message.
- **Every reading is scheduled from the start of the run**, not from the previous reading, so small delays do not add up.
- **The planned and actual time of every reading are saved**, so the timing can be checked afterwards.
- **The timeout is set after connecting.** On Windows, setting it before made connecting slower. At 100 Hz, this reduced
  the largest delay from 118.6 ms to 1.4 ms.

### Statistics

The metrics come from Python's `statistics` module, so no additional library is needed. The standard deviation is the
sample standard deviation, because the readings are a sample of the ammeter's behaviour. A metric that cannot be
calculated is saved as empty instead of a misleading 0.

### Performance consistency

A run is consistent if the readings vary little, almost all of them succeed and they are taken on time. Variation is
measured as standard deviation / mean, so the same limit can be used for ammeters with very different currents.

The limits (30 %, 95 % and 10 %) are chosen defaults, not values from the exercise, and can be changed in `config.yaml`.
The emulators return a new random value for every reading, so a high variation, and the verdict `inconsistent`, is
expected with them. The verdict is information only and does not make a test run fail.

### Visualization

Each run gets one image with the readings over time and their distribution. Plots are created after the result is saved,
so a plotting problem never loses measurements. They are drawn directly to a file, so no display is needed. A new plot
type needs one drawing function and one entry in `PLOT_TYPES`.

### Result management

- **One JSON file per run:** readable, easy to process and without a database.
- **Unique run ID:** made of the start time, the ammeter and a random part. It is also the file name, so runs are sorted by
  time.
- **Complete data:** each file holds all readings and the metadata, so a run can be analyzed or plotted again later.
- **Safe saving:** a result is first written to a temporary file, so an interruption never leaves a half-written result.
- **Comparison only within one ammeter type:** the emulators simulate different, unrelated currents, so comparing them
  with each other would say nothing about their accuracy.

### Error handling

A failed reading does not stop the test. It is saved with its error message, and the run continues. The run status shows
the outcome: `completed`, `partial` or `failed`. Invalid settings are rejected before sampling starts. The exit code
separates failed readings (1) from a test that could not be carried out (2), so the framework can be used in automation.

## 4. Libraries

| Library | Used for |
|---|---|
| PyYAML | Reading the configuration file |
| matplotlib | Drawing the plots |

Everything else uses the Python standard library. `requirements.txt` also lists numpy, scipy, seaborn and pandas from the
original project, but this code does not import them.

## 5. Testing

The framework was tested manually on Windows 11 with Python 3.12:

- Normal runs with different sampling settings, and invalid or conflicting settings
- Saved statistics and consistency values compared with a separate calculation from the saved readings
- Ammeter faults: not running, wrong command, no answer, invalid or incomplete answers, and occasional failures
- Retrieving, comparing and plotting archived runs, including unknown and invalid run IDs

The GitHub Actions workflow `.github/workflows/cross-platform.yml` runs `main.py` and the framework on Linux, Windows and
macOS after every push. It runs the framework twice in a row to check that the emulators can be restarted.

There is no automated test suite. It would be the next improvement, followed by the accuracy assessment.
