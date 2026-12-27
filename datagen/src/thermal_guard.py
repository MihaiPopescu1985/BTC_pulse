"""Pause a long run while the database drive or the processor is too hot.

Parsing the whole chain keeps one NVMe drive busy for hours, which heats it past
the point where it throttles itself. ``wait_until_cool()`` is called between
files: it reads the drive's composite temperature and, above ``PAUSE_AT``, waits
until the drive has come back below ``RESUME_AT`` before letting the run go on.
A pause is normal and is printed, so a run that looks stalled can be recognised.
The processor is then given the same treatment, with limits of its own.

The temperature comes from the ``hwmon`` entry of the NVMe controller holding the
database directory. Kernels place it either on the controller or on its PCI
device, so both are searched. When no sensor is found the guard disables itself
and says so once: a missing sensor must not stop a run that would otherwise
work. The processor has a ``hwmon`` entry of its own, named after its driver.
"""
from __future__ import annotations

import functools
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from datagen import paths

# The drive warns at 75 °C and is critical at 80 °C. Pausing well below that
# leaves room for the heat already in the controller to spread. Going on is not
# put much lower: an idle machine slows its fan, so a drive that has worked for
# hours may never get as cool as one that has just been started.
PAUSE_AT = 68
RESUME_AT = 62
POLL_SECONDS = 30

# The processor slows itself down at 100 °C. It heats up and cools down within
# seconds, so it is looked at more often than the drive.
PROCESSOR_PAUSE_AT = 90
PROCESSOR_RESUME_AT = 75
PROCESSOR_POLL_SECONDS = 5

SENSOR_NAME = "nvme"
PROCESSOR_SENSOR_NAMES = ("coretemp", "k10temp")  # Intel, AMD
TEMPERATURE_FILE = "temp1_input"
MILLIDEGREES = 1000

_sensor: Path | None = None
_sensor_searched = False


def find_sensor(path: str | Path, sys_root: str | Path = "/sys") -> Path | None:
    """Return the ``hwmon`` directory of the NVMe drive holding ``path``.

    Walks up from the filesystem's block device through its parent devices,
    looking for an ``hwmon`` named ``nvme`` that exposes a temperature. Returns
    None when there is none, which is the case for any drive that is not NVMe.

    ``sys_root`` exists so the search can be run against a prepared tree instead
    of the live ``/sys``.
    """
    device = os.stat(path).st_dev
    block = Path(sys_root) / "dev" / "block" / f"{os.major(device)}:{os.minor(device)}"
    if not block.exists():
        return None

    current = Path(os.path.realpath(block))
    root = Path(os.path.realpath(sys_root))
    while current != root and root in current.parents:
        for hwmon in sorted(current.glob("hwmon*/hwmon*")) + sorted(current.glob("hwmon*")):
            name = hwmon / "name"
            if (
                name.is_file()
                and name.read_text().strip() == SENSOR_NAME
                and (hwmon / TEMPERATURE_FILE).is_file()
            ):
                return hwmon
        current = current.parent
    return None


def find_processor_sensor(sys_root: str | Path = "/sys") -> Path | None:
    """Return the ``hwmon`` directory of the processor, or None when there is none."""
    for hwmon in sorted(Path(sys_root).glob("class/hwmon/hwmon*")):
        name = hwmon / "name"
        if (
            name.is_file()
            and name.read_text().strip() in PROCESSOR_SENSOR_NAMES
            and (hwmon / TEMPERATURE_FILE).is_file()
        ):
            return hwmon
    return None


def forget_sensor() -> None:
    """Drop the cached sensors, so the next read searches again."""
    global _sensor, _sensor_searched
    _sensor = None
    _sensor_searched = False
    _processor_sensor.cache_clear()


def read_temperature() -> float | None:
    """Composite temperature of the database drive in °C, or None if unavailable.

    None covers every reason the guard cannot act: no NVMe sensor, an
    unreadable file, a value that is not a number. The caller treats all of them
    the same way -- carry on without pausing.
    """
    global _sensor, _sensor_searched

    if not _sensor_searched:
        _sensor_searched = True
        directory = paths.database_dir()
        try:
            _sensor = find_sensor(directory)
        except OSError:
            _sensor = None
        if _sensor is None:
            print(
                f"Warning: no NVMe temperature sensor found for {directory}; "
                "thermal guard disabled."
            )

    return _read(_sensor)


def read_processor_temperature() -> float | None:
    """Temperature of the whole processor in °C, or None if unavailable."""
    return _read(_processor_sensor())


@functools.cache
def _processor_sensor() -> Path | None:
    try:
        sensor = find_processor_sensor()
    except OSError:
        sensor = None
    if sensor is None:
        print("Warning: no processor temperature sensor found; only the drive is watched.")
    return sensor


def _read(sensor: Path | None) -> float | None:
    if sensor is None:
        return None
    try:
        return int((sensor / TEMPERATURE_FILE).read_text()) / MILLIDEGREES
    except (OSError, ValueError):
        return None


def wait_until_cool(*, verbose: bool = True) -> None:
    """Block while the drive or the processor is too hot.

    Returns at once when both are cool enough, or when no temperature can be
    read at all. ``verbose`` controls only the per-poll lines; the pause and
    resume lines always print, because they are the explanation for a run that
    appears to have stopped.
    """
    _wait("drive", read_temperature, PAUSE_AT, RESUME_AT, POLL_SECONDS, verbose)
    _wait(
        "processor", read_processor_temperature,
        PROCESSOR_PAUSE_AT, PROCESSOR_RESUME_AT, PROCESSOR_POLL_SECONDS, verbose,
    )


def _wait(
    what: str, read: Callable[[], float | None],
    pause_at: int, resume_at: int, poll_seconds: int, verbose: bool,
) -> None:
    temperature = read()
    if temperature is None or temperature < pause_at:
        return

    _announce(f"{what} at {_degrees(temperature)}, pausing until it is below {resume_at} °C...")
    while temperature is not None and temperature >= resume_at:
        time.sleep(poll_seconds)
        temperature = read()
        if verbose:
            _announce(f"  {_degrees(temperature)}")
    _announce(f"{what} at {_degrees(temperature)}, continuing.")


def _degrees(temperature: float | None) -> str:
    """Format a reading, including the one that could not be taken.

    A sensor can stop answering in the middle of a pause -- the drive is
    unmounted, the controller resets -- and the pause then ends with nothing to
    report. Formatting that as a number is how the guard used to crash during
    the long run it exists to protect.
    """
    return "an unknown temperature" if temperature is None else f"{temperature:.0f} °C"


def _announce(message: str) -> None:
    print(f"{datetime.now():%H:%M:%S} {message}", flush=True)
