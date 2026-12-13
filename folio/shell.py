"""Launch PowerShell in a selected directory without building a shell command."""
from __future__ import annotations
import os
from pathlib import Path
import subprocess
import sys


def resolve_powershell(env=None):
    """Prefer PowerShell 7, then Windows PowerShell. Use absolute executable paths."""
    env = os.environ if env is None else env
    program_dirs = [env.get(k) for k in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)")]
    system_root = env.get("SystemRoot") or env.get("WINDIR")
    paths = []
    for raw in env.get("PATH", "").split(os.pathsep):
        raw = os.path.expandvars(raw.strip().strip('"'))
        if raw and Path(raw).is_absolute():
            paths.append(Path(raw))
    candidates = [
        *(Path(p) / "PowerShell" / "7" / "pwsh.exe" for p in program_dirs if p and Path(p).is_absolute()),
        *(p / "pwsh.exe" for p in paths),
        *([Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"]
          if system_root and Path(system_root).is_absolute() else []),
        *(p / "powershell.exe" for p in paths),
    ]
    for p in candidates:
        if p.is_file():
            return str(p)
    raise FileNotFoundError("PowerShell was not found. Install PowerShell 7 or use Windows PowerShell.")


def launch_powershell(directory):
    if sys.platform != "win32":
        raise OSError("PowerShell Here is currently supported on Windows.")
    folder = Path(directory).absolute()
    if not folder.is_dir():
        raise NotADirectoryError(f"Folder unavailable: {folder}")
    executable = resolve_powershell()
    # PyInstaller changes the Windows DLL search directory for the frozen app.
    # Clear it for the child only, then immediately restore it in Folio.
    dll = None
    frozen_dir = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and frozen_dir:
        import ctypes
        dll = ctypes.WinDLL("kernel32", use_last_error=True).SetDllDirectoryW
        dll.argtypes = [ctypes.c_wchar_p]
        dll.restype = ctypes.c_int
        if not dll(None):
            raise ctypes.WinError(ctypes.get_last_error())
    try:
        # cwd is passed directly to CreateProcess, never interpolated into a shell command.
        subprocess.Popen([executable, "-NoLogo", "-NoExit"],
                         cwd=str(folder), shell=False,
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10))
    finally:
        if dll is not None:
            dll(str(frozen_dir))
    return Path(executable).name
