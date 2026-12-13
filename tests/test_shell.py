import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from folio.shell import resolve_powershell, launch_powershell


class PowerShellTests(unittest.TestCase):
    def test_prefer_pwsh_and_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);program=p/"Program Files";modern=program/"PowerShell"/"7"/"pwsh.exe"
            classic=p/"Windows"/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
            for exe in (modern,classic):exe.parent.mkdir(parents=True);exe.touch()
            env={"ProgramFiles":str(program),"SystemRoot":str(p/"Windows"),"PATH":""}
            self.assertEqual(resolve_powershell(env),str(modern))
            modern.unlink()
            self.assertEqual(resolve_powershell(env),str(classic))

    def test_launch_literal_directory_new_console(self):
        with tempfile.TemporaryDirectory(prefix="Folio & test (space) ") as d:
            with patch("folio.shell.sys.platform","win32"),patch("folio.shell.resolve_powershell",return_value="C:/PowerShell/pwsh.exe"),patch("folio.shell.subprocess.Popen") as popen:
                launch_powershell(d)
                args,kwargs=popen.call_args
                self.assertEqual(args[0],["C:/PowerShell/pwsh.exe","-NoLogo","-NoExit"])
                self.assertEqual(kwargs["cwd"],str(Path(d).absolute()))
                self.assertFalse(kwargs["shell"])
                self.assertEqual(kwargs["creationflags"],0x10)

    def test_missing_directory(self):
        with tempfile.TemporaryDirectory() as d,patch("folio.shell.sys.platform","win32"),patch("folio.shell.subprocess.Popen") as popen:
            with self.assertRaises(NotADirectoryError):launch_powershell(Path(d)/"missing")
            popen.assert_not_called()

    @unittest.skipUnless(sys.platform=="win32","Windows integration probe")
    def test_real_powershell_working_directory(self):
        with tempfile.TemporaryDirectory(prefix="Folio & test (space) ") as d:
            out=subprocess.check_output([resolve_powershell(),"-NoLogo","-NoProfile","-NonInteractive","-Command","(Get-Location).Path"],cwd=d,text=True,timeout=30).strip()
            self.assertEqual(os.path.normcase(out),os.path.normcase(str(Path(d).resolve())))
