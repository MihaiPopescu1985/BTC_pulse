#!/usr/bin/env python3
"""
Tests for the SSD thermal guard: sensor discovery on fake /sys trees (both
kernel layouts + no NVMe) and the pause/continue logic.

    python3 guard_check.py

Sensor discovery is given a /sys tree built here rather than the real one, so
the result does not depend on the machine it runs on.
"""
import os, sys, tempfile
from pathlib import Path

from datagen import thermal_guard as g


def main():
    ok = True
    tmp = Path(tempfile.mkdtemp())
    target = tmp / "db"; target.mkdir()
    dev = os.stat(target).st_dev; mm = f"{os.major(dev)}:{os.minor(dev)}"
    for layout in ("on-controller", "on-pci-device", "none"):
        root = tmp / f"sys-{layout}"
        pci = root / "devices/pci0000:00/0000:00:1d.0/0000:3d:00.0"
        part = pci / "nvme/nvme0/nvme0n1/nvme0n1p1"; part.mkdir(parents=True)
        hw = {"on-controller": pci / "nvme/nvme0/hwmon3", "on-pci-device": pci / "hwmon/hwmon5"}.get(layout)
        if hw:
            hw.mkdir(parents=True); (hw / "name").write_text("nvme\n"); (hw / "temp1_input").write_text("56850\n")
        other = pci.parent / "0000:00:02.0/hwmon/hwmon1"; other.mkdir(parents=True); (other / "name").write_text("acpitz\n")
        (root / "dev/block").mkdir(parents=True); os.symlink(part, root / "dev/block" / mm)
        got = g.find_sensor(target, sys_root=str(root))
        good = (got is None and hw is None) or (got is not None and hw is not None and Path(got).resolve() == hw.resolve())
        print(f"{'OK  ' if good else 'FAIL'} sensor discovery [{layout}]"); ok &= good

    g.forget_sensor()
    g.read_processor_temperature = lambda: None   # this check is about the drive
    readings = iter([71.0, 66.0, 59.0, 54.0, 50.0]); slept = []
    g.read_temperature = lambda: next(readings); g.time.sleep = lambda s: slept.append(s)
    g.wait_until_cool(verbose=False)
    good = len(slept) == 3 and next(readings) == 50.0
    print(f"{'OK  ' if good else 'FAIL'} pauses at {g.PAUSE_AT} °C, continues below {g.RESUME_AT} °C"); ok &= good
    slept.clear(); g.read_temperature = lambda: 60.0; g.wait_until_cool()
    good = not slept; print(f"{'OK  ' if good else 'FAIL'} no pause below the threshold"); ok &= good
    g.read_temperature = lambda: None; g.wait_until_cool()
    print("OK   no sensor: returns immediately")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
