"""Repeatable, disposable fixture benchmark for actual Folio builds."""
from __future__ import annotations
import ctypes
import json
import os
import platform
import statistics
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

def memory():
    if os.name == "nt":
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage", "PrivateUsage")]
        c = Counters()
        c.cb = ctypes.sizeof(c)
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        get = ctypes.WinDLL("psapi").GetProcessMemoryInfo
        get.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        get.restype = wintypes.BOOL
        if not get(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb):
            raise ctypes.WinError()
        return {"working_set_mib": round(c.WorkingSetSize/1048576,2), "peak_working_set_mib": round(c.PeakWorkingSetSize/1048576,2), "private_mib": round(c.PrivateUsage/1048576,2)}
    if sys.platform.startswith("linux"):
        data = {}
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith(("VmRSS:", "VmHWM:")):
                k, v = line.split(":", 1)
                data[k] = round(int(v.split()[0])/1024,2)
        return {"working_set_mib": data.get("VmRSS"), "peak_working_set_mib": data.get("VmHWM")}
    return {}


def run(output, started):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest
    from .app import Window
    from .state import fresh, workspace, tab, atomic_write
    from .style import STYLE
    from . import __version__
    if "--software-rendering" in sys.argv:
        os.environ.setdefault("QT_OPENGL", "software")
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    with TemporaryDirectory(prefix="folio-benchmark-") as d:
        setup = perf_counter()
        root = Path(d)
        folder = root / "files"
        folder.mkdir()
        for i in range(5000):
            (folder / f"file-{i:05}.txt").touch()
        other = root / "other"
        other.mkdir()
        state = fresh()
        state["Workspaces"] = [workspace("Benchmark", str(folder))]
        state["Workspaces"][0]["Tabs"].append(tab(str(other)))
        path = root / "session.json"
        atomic_write(path, state)
        fixture_ms = (perf_counter()-setup)*1000
        window = Window(path)
        window.show()
        app.processEvents()
        shown = (perf_counter()-started)*1000-fixture_ms
        deadline = perf_counter()+30
        while window.model.rowCount(window.files.rootIndex()) < 5000 and perf_counter() < deadline:
            QTest.qWait(20)
        count = window.model.rowCount(window.files.rootIndex())
        if count != 5000:
            raise RuntimeError(f"Expected 5000 entries, got {count}")
        ready = (perf_counter()-started)*1000-fixture_ms
        QTest.qWait(350)
        idle = memory()
        times = []
        for i in range(30):
            tick = perf_counter()
            window.tabs.setCurrentIndex((i+1)%2)
            app.processEvents()
            times.append((perf_counter()-tick)*1000)
        QTest.qWait(200)
        result = {
            "version": __version__, "platform": platform.platform(), "python": platform.python_version(),
            "qt_platform": app.platformName(), "logical_cpus": os.cpu_count(),
            "software_rendering_requested": "--software-rendering" in sys.argv,
            "packaged": bool(getattr(sys,"frozen",False)), "fixture_entries": count,
            "startup_to_window_ms": round(shown,2), "startup_to_ready_ms": round(ready,2),
            "fixture_setup_excluded_ms": round(fixture_ms,2), "idle_after_listing": idle,
            "after_30_tab_switches": memory(),
            "tab_switch_median_ms": round(statistics.median(times),2),
            "tab_switch_p95_ms": round(sorted(times)[math.ceil(len(times)*.95)-1],2),
            "notes": "Synthetic local directory. Window-shown timing begins at Python entrypoint, excludes fixture creation and does not include OS loader time. Tab switches include session persistence; no physical GPU claims."
        }
        Path(output).write_text(json.dumps(result,indent=2),encoding="utf-8")
        window.close()
    return 0
