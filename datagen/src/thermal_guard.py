"""Pause a long run while the database drive is too hot.

Parsing the whole chain keeps one NVMe drive busy for hours, which heats it past
the point where it throttles itself. ``wait_until_cool()`` is called between
files: it reads the drive's composite temperature and, above ``PAUSE_AT``, waits
until the drive has come back below ``RESUME_AT`` before letting the run go on.
A pause is normal and is printed, so a run that looks stalled can be recognised.

The temperature comes from the ``hwmon`` entry of the NVMe controller holding the
database directory. Kernels place it either on the controller or on its PCI
device, so both are searched. When no sensor is found the guard disables itself
and says so once: a missing sensor must not stop a run that would otherwise
work.
"""
from __future__ import annotations

import os
import time
from datetime import datetime
from pathlib import Path

from datagen import paths

# The drive warns at 75 °C and is critical at 80 °C. Pausing well below that
# leaves room for the heat already in the controller to spread.
PAUSE_AT = 68
RESUME_AT = 55
POLL_SECONDS = 30

SENSOR_NAME = "nvme"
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


def forget_sensor() -> None:
    """Drop the cached sensor, so the next read searches again."""
    global _sensor, _sensor_searched
    _sensor = None
    _sensor_searched = False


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

    if _sensor is None:
        return None
    try:
        return int((_sensor / TEMPERATURE_FILE).read_text()) / MILLIDEGREES
    except (OSError, ValueError):
        return None


def wait_until_cool(*, verbose: bool = True) -> None:
    """Block while the database drive is at or above ``PAUSE_AT``.

    Returns at once when the drive is cool enough, or when no temperature can be
    read at all. ``verbose`` controls only the per-poll lines; the pause and
    resume lines always print, because they are the explanation for a run that
    appears to have stopped.
    """
    temperature = read_temperature()
    if temperature is None or temperature < PAUSE_AT:
        return

    _announce(f"drive at {_degrees(temperature)}, pausing until it is below {RESUME_AT} °C...")
    while temperature is not None and temperature >= RESUME_AT:
        time.sleep(POLL_SECONDS)
        temperature = read_temperature()
        if verbose:
            _announce(f"  {_degrees(temperature)}")
    _announce(f"drive at {_degrees(temperature)}, continuing.")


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
