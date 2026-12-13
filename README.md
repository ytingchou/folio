# Folio

**Your files. Your focus.** A lightweight, Windows-first, local-first file manager built around workspaces.

Folio 0.2 migrates the desktop interface from C# / WPF to **Python 3.12 + PySide6 + Qt Widgets**. No Electron, Chromium, web server, or GPU is required. All implemented features are available without paywalls, sign-in or telemetry.

## Features

- Workspaces, independent tabs and active-tab recovery
- Named, colored tab groups with filtering, membership management and draggable tab order
- Bookmarks and Quick Locations with editing
- JSON import/export (all, workspace, groups, bookmarks, quick)
- Native, asynchronous directory model, virtualized tree view, file-name filter and history
- Native Qt Markdown and text preview; links/resources are not fetched
- Open, create folders, rename, OS file clipboard copy/paste, cut/move, Recycle Bin
- Central keyboard shortcuts guide
- Atomic session persistence, backup recovery and single-instance lock

## Download (Windows 10/11 x64)

Download the portable ZIP from [Releases](https://github.com/ytingchou/folio/releases), extract it, and launch `Folio.exe`. Keep the `_internal` directory beside the executable: the app uses dynamic Qt and Python libraries bundled by PyInstaller. No Python installation required.

For restricted corporate networks, every published version tag also contains the compiled app directory (not Git LFS):

```powershell
git clone --branch v0.2.0 --depth 1 https://github.com/ytingchou/folio.git
cd folio\binaries\win-x64
.\Folio.exe --software-rendering
```

Qt Widgets uses raster rendering by default. `--software-rendering` additionally sets the Qt OpenGL selection to software; no Qt Quick or browser engine is used.

## Source development (Windows; Linux secondary)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python run_folio.py
```

Tests:
```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

Windows portable build:
```powershell
python -m pip install -r requirements-build.txt
python -m PyInstaller --noconfirm --clean --onedir --windowed --name Folio run_folio.py
.\dist\Folio\Folio.exe
```

The Windows workflow runs state and offscreen UI tests, packages and smoke-tests the executable, and can publish a new tag via manual dispatch with a version such as `v0.3.0`. The tag stores the app directory under `binaries/win-x64`; the release asset is a ZIP. An existing version tag is never overwritten.

## Shortcuts

| Shortcut | Action |
|---|---|
| Ctrl+T / Ctrl+W | New / close tab |
| Ctrl+Tab / Ctrl+Shift+Tab | Next / previous tab |
| Ctrl+L / Ctrl+K | Address / filter files |
| Alt+Left / Right / Up | Back / forward / parent |
| F5 / F2 | Refresh / rename |
| Ctrl+C / X / V | Copy / cut / paste files (file view focused) |
| Ctrl+Shift+N | New folder |
| Delete / Enter | Recycle / open selected (file view focused) |
| Ctrl+Shift+W / Ctrl+Shift+G | New workspace / group |
| F1 | All shortcuts |

## Data and recovery

Windows uses `%LOCALAPPDATA%\Folio\session.json`, preserving the original WPF version's JSON schema; old group colors are added automatically. Linux uses `~/.local/share/Folio/session.json`. Each state mutation saves with an atomic replacement and fsync. A previous valid state is retained in `session.json.bak`; a lock prevents multiple instances writing concurrently. Sudden power loss can still lose the newest mutation. Exports contain local paths and should be shared carefully.

## Current limitations and testing

- First PySide6 port; not yet a complete Windows Explorer replacement.
- Named colored tab groups are draggable via their tabs and filterable, but are not yet full Chrome-style collapsible group chips.
- File copy/move conflicts stop instead of overwriting. Multi-file operations may partially complete before an error; no undo yet.
- UI tests run headlessly and executable startup is smoke-tested; manual Windows VM UX and memory benchmarks are still needed. No performance numbers are claimed yet.
- Python/Qt Widgets source runs on Linux where the required platform libraries are installed; portable Linux distribution is not yet published.

## Dependencies

PySide6 Essentials and its Qt libraries are provided under their upstream license terms (including applicable LGPL/GPL licensing); the portable layout keeps Qt shared libraries separate from the executable. Python, PyInstaller and Send2Trash retain their respective upstream licenses. See their respective projects for license texts and source availability. The software itself currently has no separately declared source license.
