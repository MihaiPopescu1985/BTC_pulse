"""Tests for the thermal guard of the database drive and the processor.

No real drive and no real ``/sys``: sensor discovery runs against prepared
trees, and every temperature is supplied by the test. Nothing ever sleeps.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from datagen import paths, thermal_guard
from datagen.thermal_guard import TEMPERATURE_FILE


@pytest.fixture(autouse=True)
def forget_the_cached_sensor():
    """The sensor is found once per process, so each test starts clean."""
    thermal_guard.forget_sensor()
    yield
    thermal_guard.forget_sensor()


@pytest.fixture
def no_sleeping(monkeypatch):
    """Record the waits instead of taking them."""
    slept: list[float] = []
    monkeypatch.setattr(thermal_guard.time, "sleep", slept.append)
    return slept


@pytest.fixture
def sys_tree(tmp_path):
    """Build a /sys tree for a drive, with the sensor where a kernel puts it."""

    def _build(layout: str, *, millidegrees: str = "56850", sensor_name: str = "nvme"):
        target = tmp_path / "db"
        target.mkdir(exist_ok=True)
        device = os.stat(target).st_dev
        node = f"{os.major(device)}:{os.minor(device)}"

        root = tmp_path / f"sys-{layout}-{sensor_name}"
        pci = root / "devices/pci0000:00/0000:00:1d.0/0000:3d:00.0"
        partition = pci / "nvme/nvme0/nvme0n1/nvme0n1p1"
        partition.mkdir(parents=True)

        hwmon = {
            "on-controller": pci / "nvme/nvme0/hwmon3",
            "on-pci-device": pci / "hwmon/hwmon5",
            "sensor-without-temperature": pci / "nvme/nvme0/hwmon3",
        }.get(layout)
        if hwmon is not None:
            hwmon.mkdir(parents=True)
            (hwmon / "name").write_text(f"{sensor_name}\n")
            if layout != "sensor-without-temperature":
                (hwmon / TEMPERATURE_FILE).write_text(f"{millidegrees}\n")

        # A sensor of a different kind on the way up, which must be ignored.
        other = pci / "nvme/hwmon9"
        other.mkdir(parents=True)
        (other / "name").write_text("acpitz\n")
        (other / TEMPERATURE_FILE).write_text("40000\n")

        (root / "dev/block").mkdir(parents=True)
        os.symlink(partition, root / "dev/block" / node)
        return target, root, hwmon

    return _build


# --- finding the sensor -----------------------------------------------------


@pytest.mark.parametrize("layout", ["on-controller", "on-pci-device"])
def test_the_sensor_is_found_where_either_kernel_puts_it(sys_tree, layout):
    target, root, hwmon = sys_tree(layout)

    found = thermal_guard.find_sensor(target, sys_root=root)

    assert found is not None
    assert Path(found).resolve() == hwmon.resolve()


def test_a_drive_without_an_nvme_sensor_is_reported_as_none(sys_tree):
    target, root, _ = sys_tree("none")

    assert thermal_guard.find_sensor(target, sys_root=root) is None


def test_a_sensor_of_another_kind_is_not_mistaken_for_the_drive(sys_tree):
    """An acpitz sensor sits on the path up; only the nvme one counts."""
    target, root, _ = sys_tree("on-controller", sensor_name="acpitz")

    assert thermal_guard.find_sensor(target, sys_root=root) is None


def test_a_sensor_without_a_temperature_file_is_skipped(sys_tree):
    target, root, _ = sys_tree("sensor-without-temperature")

    assert thermal_guard.find_sensor(target, sys_root=root) is None


def test_a_missing_block_device_entry_is_reported_as_none(tmp_path):
    (tmp_path / "sys").mkdir()

    assert thermal_guard.find_sensor(tmp_path, sys_root=tmp_path / "sys") is None


# --- reading the temperature ------------------------------------------------


def test_millidegrees_become_degrees(sys_tree, monkeypatch):
    target, root, hwmon = sys_tree("on-controller", millidegrees="56850")
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(target))
    monkeypatch.setattr(thermal_guard, "find_sensor", lambda path: hwmon)

    assert thermal_guard.read_temperature() == pytest.approx(56.85)


def test_an_unreadable_sensor_reads_as_none(tmp_path, monkeypatch):
    hwmon = tmp_path / "hwmon3"
    hwmon.mkdir()
    monkeypatch.setattr(thermal_guard, "find_sensor", lambda path: hwmon)

    assert thermal_guard.read_temperature() is None


def test_a_sensor_that_is_not_a_number_reads_as_none(tmp_path, monkeypatch):
    hwmon = tmp_path / "hwmon3"
    hwmon.mkdir()
    (hwmon / TEMPERATURE_FILE).write_text("warm\n")
    monkeypatch.setattr(thermal_guard, "find_sensor", lambda path: hwmon)

    assert thermal_guard.read_temperature() is None


def test_no_sensor_reads_as_none_and_says_so_once(monkeypatch, capsys):
    monkeypatch.setattr(thermal_guard, "find_sensor", lambda path: None)

    assert thermal_guard.read_temperature() is None
    assert thermal_guard.read_temperature() is None

    assert capsys.readouterr().out.count("thermal guard disabled") == 1


def test_a_sensor_search_that_raises_disables_the_guard(monkeypatch, capsys):
    def explode(path):
        raise OSError("no such device")

    monkeypatch.setattr(thermal_guard, "find_sensor", explode)

    assert thermal_guard.read_temperature() is None
    assert "thermal guard disabled" in capsys.readouterr().out


def test_the_sensor_is_searched_for_only_once(monkeypatch, tmp_path):
    hwmon = tmp_path / "hwmon3"
    hwmon.mkdir()
    (hwmon / TEMPERATURE_FILE).write_text("50000\n")
    searches = []

    def count(path):
        searches.append(path)
        return hwmon

    monkeypatch.setattr(thermal_guard, "find_sensor", count)

    thermal_guard.read_temperature()
    thermal_guard.read_temperature()
    assert len(searches) == 1

    thermal_guard.forget_sensor()
    thermal_guard.read_temperature()
    assert len(searches) == 2


# --- the pause --------------------------------------------------------------


def _readings(monkeypatch, *values):
    series = iter(values)
    monkeypatch.setattr(thermal_guard, "read_temperature", lambda: next(series))
    monkeypatch.setattr(thermal_guard, "read_processor_temperature", lambda: None)
    return series


def _processor_readings(monkeypatch, *values):
    series = iter(values)
    monkeypatch.setattr(thermal_guard, "read_temperature", lambda: 40.0)
    monkeypatch.setattr(thermal_guard, "read_processor_temperature", lambda: next(series))
    return series


def test_a_cool_drive_is_not_waited_for(monkeypatch, no_sleeping):
    _readings(monkeypatch, 60.0)

    thermal_guard.wait_until_cool()

    assert no_sleeping == []


def test_a_hot_drive_is_polled_until_it_is_below_the_resume_point(monkeypatch, no_sleeping):
    remaining = _readings(monkeypatch, 71.0, 66.0, 63.0, 54.0, 50.0)

    thermal_guard.wait_until_cool(verbose=False)

    assert no_sleeping == [thermal_guard.POLL_SECONDS] * 3
    assert next(remaining) == 50.0, "it must stop at the first reading below RESUME_AT"


def test_no_sensor_means_no_pause(monkeypatch, no_sleeping):
    _readings(monkeypatch, None)

    thermal_guard.wait_until_cool()

    assert no_sleeping == []


def test_a_sensor_lost_during_the_pause_ends_it_without_crashing(monkeypatch, no_sleeping, capsys):
    """The failure this module exists to stop.

    A drive can be unmounted, or its controller reset, in the middle of a pause.
    The reading then comes back as nothing, and formatting that as a number used
    to raise TypeError -- killing the hours-long run the guard was protecting.
    """
    _readings(monkeypatch, 71.0, None)

    thermal_guard.wait_until_cool()

    assert no_sleeping == [thermal_guard.POLL_SECONDS]
    assert "unknown temperature" in capsys.readouterr().out


def test_the_pause_is_announced_even_when_quiet(monkeypatch, no_sleeping, capsys):
    """A run that looks stalled has to be explainable."""
    _readings(monkeypatch, 71.0, 50.0)

    thermal_guard.wait_until_cool(verbose=False)

    printed = capsys.readouterr().out
    assert "pausing until it is below" in printed
    assert "continuing" in printed


def test_verbose_adds_a_line_for_every_poll(monkeypatch, no_sleeping, capsys):
    _readings(monkeypatch, 71.0, 66.0, 50.0)

    thermal_guard.wait_until_cool(verbose=True)

    printed = capsys.readouterr().out
    assert "66 °C" in printed


# --- the processor ----------------------------------------------------------


@pytest.mark.parametrize("name, found", [("coretemp", True), ("k10temp", True), ("acpitz", False)])
def test_the_processor_sensor_is_told_apart_by_its_name(tmp_path, name, found):
    for number, sensor in enumerate(("nvme", name)):
        hwmon = tmp_path / f"class/hwmon/hwmon{number}"
        hwmon.mkdir(parents=True)
        (hwmon / "name").write_text(f"{sensor}\n")
        (hwmon / TEMPERATURE_FILE).write_text("62000\n")

    sensor = thermal_guard.find_processor_sensor(tmp_path)

    assert (sensor is not None and sensor.name == "hwmon1") is found


def test_a_hot_processor_is_waited_for_with_its_own_limits(monkeypatch, no_sleeping, capsys):
    remaining = _processor_readings(monkeypatch, 95.0, 80.0, 74.0, 60.0)

    thermal_guard.wait_until_cool(verbose=False)

    assert no_sleeping == [thermal_guard.PROCESSOR_POLL_SECONDS] * 2
    assert next(remaining) == 60.0
    assert "processor at 95 °C, pausing" in capsys.readouterr().out


def test_a_processor_that_is_merely_warm_is_not_waited_for(monkeypatch, no_sleeping):
    """It is past the drive's limit here, which is not the limit it is held to."""
    _processor_readings(monkeypatch, thermal_guard.PROCESSOR_PAUSE_AT - 1.0)

    thermal_guard.wait_until_cool()

    assert no_sleeping == []


def test_a_missing_processor_sensor_is_said_once_and_stops_nothing(monkeypatch, capsys):
    monkeypatch.setattr(thermal_guard, "find_processor_sensor", lambda: None)

    assert thermal_guard.read_processor_temperature() is None
    assert thermal_guard.read_processor_temperature() is None

    assert capsys.readouterr().out.count("only the drive is watched") == 1


# --- the thresholds ---------------------------------------------------------


def test_the_thresholds_leave_room_below_the_drive_warning_point():
    assert thermal_guard.RESUME_AT < thermal_guard.PAUSE_AT < 75, (
        "the drive warns at 75 °C; pausing at or above that is too late"
    )
    assert thermal_guard.POLL_SECONDS > 0


def test_the_processor_is_paused_before_it_slows_itself_down():
    assert thermal_guard.PROCESSOR_RESUME_AT < thermal_guard.PROCESSOR_PAUSE_AT < 100
