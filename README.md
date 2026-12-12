# Folio

**Your files. Your focus.** A Windows-first, local-first file manager designed for task switching and productive workflows. All implemented features are available for free; no subscription, account, telemetry, or cloud service.

## Features (v0.1.0)
- Workspaces with independent tabs, tab groups and active-tab recovery.
- Create, rename, remove and filter named tab groups; assign or ungroup tabs.
- Persistent bookmarks and Quick Locations with editable names and paths.
- JSON import/export: complete session, current workspace, groups, bookmarks, and quick locations.
- Asynchronous directory listing, virtualized file rows, folder filtering, navigation history.
- Preview Markdown headings and lists plus text/JSON/log files, capped at 100,000 characters; no browser or remote content fetching.
- File and folder open, rename, copy, cut, paste, create folders, Recycle Bin.
- Keyboard shortcut guide (F1).
- Automatic session saves after workspace/navigation changes; atomic replacement, forced best-effort disk flush, and previous-session backup.

## Getting started
Windows 10/11 x64. Obtain the portable executable from a successful Actions build or a release. For restricted corporate networks, a release workflow can commit the executable directly into a version tag:
```powershell
git clone --branch v0.1.0 --depth 1 https://github.com/ytingchou/folio.git
.\folio\binaries\win-x64\Folio.exe
```
The example works after the repository and tag are published. For software rendering on GPUs unavailable in virtual machines:
```powershell
.\Folio.exe --software-rendering
```
No administrator access is needed by design. File access is subject to your Windows permissions.

## Build from source
Install .NET 8 SDK on Windows.
```powershell
dotnet run --project src/Folio
dotnet run --project tests/StateChecks -c Release
dotnet publish src/Folio -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -o dist
```
Run the Windows build workflow manually with a new version input (e.g. v0.1.0) to create a version tag and GitHub release. Leaving the input blank builds an artifact only. No binary is committed to main.

## Keyboard shortcuts
| Shortcut | Action |
|---|---|
| Ctrl+T / Ctrl+W | New / close tab |
| Ctrl+Tab / Ctrl+Shift+Tab | Switch tabs |
| Ctrl+L | Address |
| Ctrl+K | Filter current folder |
| Alt+Left / Right / Up | Back / forward / parent |
| F5 | Refresh |
| F2 | Rename selected |
| Ctrl+C / X / V | Internal file clipboard |
| Ctrl+Shift+N | New folder |
| Delete | Recycle selected (confirmation) |
| Enter | Open selected |
| F1 | All shortcuts |

## Persistence and privacy
State is stored in `%LOCALAPPDATA%\Folio\session.json` with a previous version at `session.json.bak`. Startup restores valid state or falls back to the previous version. An abrupt outage during disk writes can still lose the newest change; export periodically. JSON exports contain local paths and should be shared carefully. Import does not execute files. Importing all replaces state only after confirmation; other scopes append.

## Current limitations
This is a first implementation, not a full Windows Explorer replacement. No measured RAM/latency claims yet. Markdown rendering is basic, groups use a selector rather than Chrome-style draggable colored chips, and clipboard is internal. There is no Linux build, shell namespace integration, file operation undo, or full crash/power-loss validation yet. Windows build and integration testing are required before describing the software as production-ready. Avoid using multiple instances concurrently.

## Roadmap
- Colored collapsible groups with drag-and-drop and keyboard commands
- Full Markdown, image preview, dual pane, quick location palette
- Multi-instance coordination, crash recovery fault tests
- Safe file operations with conflict previews and undo, native clipboard integration
- Benchmark startup, peak/idle memory, large directories and software-rendered VM performance
