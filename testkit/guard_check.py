#!/usr/bin/env python3
"""
Tests for the SSD thermal guard: sensor discovery on fake /sys trees (both
kernel layouts + no NVMe) and the pause/continue logic.

    python3 guard_check.py --datagen
    python3 guard_check.py --module statistics/src/data/query.py

Each ADAPTER below names the same five things in one implementation, so the
checks themselves do not know which one is running.
"""
import argparse, importlib.util, os, sys, tempfile
from pathlib import Path
from types import SimpleNamespace


def query_module(path):
    """The implementation in statistics/src/data/query.py."""
    path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location("module_under_test", path)
    q = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parents[2]))
    spec.loader.exec_module(q)
    return SimpleNamespace(
        module=q, find_sensor=q._nvme_hwmon_dir, wait=q.thermal_guard,
        reading="read_ssd_temperature", forget=lambda: None,
        pause_at=q.THERMAL_PAUSE_AT, resume_at=q.THERMAL_RESUME_AT)


def datagen_package():
    """The implementation in datagen/src/thermal_guard.py."""
    from datagen import thermal_guard as g
    return SimpleNamespace(
        module=g, find_sensor=g.find_sensor, wait=g.wait_until_cool,
        reading="read_temperature", forget=g.forget_sensor,
        pause_at=g.PAUSE_AT, resume_at=g.RESUME_AT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--module", help="path to query.py")
    ap.add_argument("--datagen", action="store_true")
    a = ap.parse_args()
    if bool(a.module) == a.datagen:
        ap.error("pass either --module PATH or --datagen")
    g = datagen_package() if a.datagen else query_module(a.module)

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

    g.forget()
    readings = iter([71.0, 66.0, 59.0, 54.0, 50.0]); slept = []
    setattr(g.module, g.reading, lambda: next(readings)); g.module.time.sleep = lambda s: slept.append(s)
    g.wait(verbose=False)
    good = len(slept) == 3 and next(readings) == 50.0
    print(f"{'OK  ' if good else 'FAIL'} pauses at {g.pause_at} °C, continues below {g.resume_at} °C"); ok &= good
    slept.clear(); setattr(g.module, g.reading, lambda: 60.0); g.wait()
    good = not slept; print(f"{'OK  ' if good else 'FAIL'} no pause below the threshold"); ok &= good
    setattr(g.module, g.reading, lambda: None); g.wait()
    print("OK   no sensor: returns immediately")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
