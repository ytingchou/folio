# Folio

**Your files. Your focus.** A lightweight, Windows-first, local-first file manager built around workspaces.

Folio 0.7.0 builds on the migration of the desktop interface from C# / WPF to **Python 3.12 + PySide6 + Qt Widgets**. No Electron, Chromium, web server, or GPU is required. All implemented features are available without paywalls, sign-in or telemetry.

**New here?** Start with the [5-minute quick start](#quick-start--your-first-5-minutes), or ask [Folio Coach](#folio-coach--help-at-the-moment-you-need-it-061) what you want to do.

## Screenshots

### Productivity workspace — split view

![Dual folder panes with explicit transfer buttons](docs/screenshots/productivity-split.webp)

[Batch rename preview](docs/screenshots/productivity-rename.webp) · [Coach file journal guide](docs/screenshots/productivity-coach.webp).

### Folio Coach — help when you get stuck

![Folio Coach provides an inline suggestion after an invalid folder path](docs/screenshots/coach-contextual.webp)

[Search by your goal](docs/screenshots/coach-search.webp) · [Traditional Chinese guidance](docs/screenshots/coach-chinese.webp).

### Context Center — Lens, File Intent and Focus

![Folio Context Center with virtual references, lifecycle, next actions and Future Me notes](docs/screenshots/context-lens.webp)

Additional actual screens: [Workspace Timeline](docs/screenshots/context-timeline.webp) · [Inbox Radar and File Families](docs/screenshots/context-radar.webp) · [Relationship graph](docs/screenshots/context-relationships.webp).

### Workspace, tab groups & Markdown preview

![Folio workspace in light mode, with colored tab groups, bookmarks and Markdown preview](docs/screenshots/workspace-light.webp)

### Dark mode

![Folio workspace in dark mode](docs/screenshots/workspace-dark.webp)

### Living Documents — recurring meetings and version history

![Living Documents with meeting occurrences, version history, review status and notes](docs/screenshots/living-documents.webp)

### Desktop Inbox & Organized Library

![Folio organizer displaying file categories, protected credentials and review-before-move controls](docs/screenshots/desktop-organizer.webp)

*Actual Folio v0.4.0 / v0.5.0 / v0.6.0 / v0.6.1 / v0.7.0 Qt Widgets screens captured with synthetic demo files on a Linux offscreen test environment. Windows file paths and platform icons may differ.*

## Features

- Command palette, workspace split view, batch rename and local file transaction journal
- Saved Smart Collections, Windows Quick Access import, path mappings and workspace launch shortcuts
- Bounded background network path checks and retry assistance

- Folio Coach: contextual help, bilingual goal-based search, and feature shortcuts without startup popups
- Context Center: workspace lenses, intent and lifecycle, focus, timeline, radar, file families, relationships and Future Me
- Unified metadata backup and restore for all modules
- Open PowerShell in the active or selected folder (Windows)
- Living Documents: versioned revisions, recurring meeting series, filename templates and review history
- Workspaces, independent tabs and active-tab recovery
- Named, colored collapsible group chips with group/tab drag-and-drop and persisted order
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
git clone --branch v0.7.0 --depth 1 https://github.com/ytingchou/folio.git
cd folio\binaries\win-x64
.\Folio.exe --software-rendering
```

Qt Widgets uses raster rendering by default. `--software-rendering` additionally sets the Qt OpenGL selection to software; no Qt Quick or browser engine is used.

## Quick start — your first 5 minutes

New to Folio? Follow this walkthrough to turn frequently used folders into a persistent workspace. You can try everything with a sample folder before touching real files.

### 1. Launch Folio

Follow the [Windows download instructions](#download-windows-1011-x64), then run `Folio.exe`. No Python installation or account is required. On a VM, use `--software-rendering` if desired.

### 2. Create your first workspace

1. Click **+** beside **WORKSPACES** (or press `Ctrl+Shift+W`).
2. Name it, for example, **Engineering**.
3. Press `Ctrl+L`, enter a folder path, and press Enter.
4. Create another workspace named **Personal** and click between them. Each workspace remembers its own tabs.

### 3. Group related folders

1. Press `Ctrl+T` to open another tab, then navigate to a related folder.
2. Select a tab and click **New group** (or press `Ctrl+Shift+G`). Name the group, for example, **Project A**.
3. Drag another tab onto its colored group chip to join; drag a tab onto the empty end of the strip to detach.
4. Click the group chip to collapse or expand it. Right-click the chip for group settings.

### 4. Save frequently used locations

- **BOOKMARKS:** Click **+** and name your current folder or provide another path, such as your project repository.
- **QUICK LOCATIONS:** Add common destinations such as Desktop, Documents or your D: library.
- Double-click a saved location to open it. Select it and click **Edit** or **Remove** to manage the shortcut; this does not delete the underlying folder.

### 5. Preview files and personalize your view

- Select a Markdown or supported text file to see the **QUICK LOOK** pane without opening a separate editor.
- Press `Ctrl+P` to show or hide the preview.
- Click **Theme** to switch between light and dark modes.
- Press `Ctrl+K` to filter filenames in the current folder.

### 6. Organize a messy desktop (optional)

For your first run, use a small folder of disposable sample files.

1. Click **Organize** (or press `Ctrl+Shift+O`).
2. Choose the inbox (Desktop, Current folder or Browse) and a separate library path, such as `D:\Folio Library`.
3. Click **Scan** to see classification suggestions. Review suspicious or ambiguous files individually. Use **Protect selected rows** for private files you want excluded.
4. Optionally click **Pin categories** to create the library folders and add them to Quick Locations.
5. Check only files you want to move. Click **Review & move checked files**, expand the detailed destination list, and confirm only after reviewing every proposed move.
6. If needed, use **History / undo…** to restore unchanged moved files when the original paths are vacant.

No files move merely by scanning. Folio does not automatically delete temporary files or move whole folders. It is not a password vault: do not use the organizer to archive plaintext credentials. See [Desktop Inbox & Organized Library](#desktop-inbox--organized-library-04) for details.

### 7. Resume tomorrow

Close and reopen Folio. Your workspaces, active tab, tab groups, bookmarks and Quick Locations are saved automatically. Use **Export** to save a JSON copy of your workspace configuration; **Import** can restore or merge the selected scope. Exported settings are not backups of the files themselves and can contain private paths.

### 8. Discover advanced features when you need them

Click **Coach** (or press `Ctrl+Shift+H`) and describe what you are trying to do in English or Traditional Chinese. Try “主管一直改簡報”, “每週例會”, “桌面太亂”, or “找回昨天的工作”. Open the relevant lesson for a practical walkthrough, then use its feature shortcut.

### Everyday cheat sheet

| What you want to do | Action |
|---|---|
| Open a folder by path | `Ctrl+L` |
| Create / switch workspace | `Ctrl+Shift+W` / click workspace |
| Create / close tab | `Ctrl+T` / `Ctrl+W` |
| Group tabs | `Ctrl+Shift+G` / drag tab onto chip |
| Search current folder | `Ctrl+K` |
| Toggle preview | `Ctrl+P` |
| Open PowerShell here | `Ctrl+Shift+P` |
| Organize Desktop | `Ctrl+Shift+O` |
| Command palette | `Ctrl+Alt+P` |
| Split view | `Ctrl+Alt+S` |
| Batch rename | `Ctrl+Alt+R` |
| Ask Folio Coach | `Ctrl+Shift+H` |
| See all shortcuts | `F1` |

**Recommended first setup:** create three workspaces — Engineering, Personal and Research — then add Desktop, Documents and your library root to Quick Locations. Keep working files on Desktop and review older items in the Organizer once a week.

## Folio Coach — help at the moment you need it (0.6.1)

Folio does not show random tips on startup. Coach waits for a specific difficulty or a user request, shows a small inline suggestion, and offers a relevant step-by-step guide.

| Situation | Coach suggests |
|---|---|
| Folder path does not exist or the filename filter finds nothing | Navigation and filter troubleshooting |
| A Context Center action lacks a selection or a lens has no matching references | File intent, focus, lenses, or file families |
| A recurring meeting has the wrong mode, or a revision plan/name is invalid | Living Documents version and recurrence workflow |
| Organizer is missing a destination or checked rows | Review-before-move workflow |
| Backup import fails or the shell cannot open | Restore or PowerShell troubleshooting |

The Coach window also covers workspace recovery, capture, timeline, inbox radar, relationships, Future Me, and the other advanced features. Search by goal, switch between English and Traditional Chinese, and jump into the relevant feature. No need to read every lesson in order.

Context tips can be dismissed for the current session, are rate-limited per event, and can be disabled in Coach settings. The search and triggers are deterministic, local rules and phrase matching, not a generative AI model. No external service, API key, telemetry, document reading, or query logging is required for Coach. Tips never automatically move, rename, or delete files. Coach covers known interaction difficulties; it does not infer arbitrary user intent, monitor other applications, or detect every possible error.

## Productivity Foundation (0.7.0)

Open **Commands** or press **Ctrl+Alt+P**. Find actions by English or Traditional Chinese labels, or switch a workspace. Each feature has a bilingual Coach lesson, searchable by goal, and relevant inline tips when an operation cannot proceed.

| Feature | First steps |
|---|---|
| Split view | Ctrl+Alt+S → second folder → Go. Select regular files in either pane and review Copy/Move arrows. Second folder and visibility are saved per workspace. |
| Batch rename | Select regular files → Ctrl+Alt+R → prefix/suffix/find/replace/numbering → inspect planned names → confirm. Extensions preserved; case-only changes and cycles rejected. |
| File journal | Commands → File journal → choose batch → expand details → confirm undo. Local write-ahead intent, identity and SHA-256 checks; only unchanged files and vacant original locations. |
| Smart Collections | New rule → folder, filename glob and recent days → Scan selected. Immediate regular files only, at most 5000 directory entries, excludes protected paths; no file content or automatic moves. |
| Quick Access import | Commands → Import Windows Quick Access → confirm additions to Quick Locations. Windows Shell may expose recent folders as well as pinned ones. |
| Path mappings | Commands → Path mappings → Add mapping. The longest whole-prefix match applies on explicit navigation, collection scans and launch shortcut, without changing files or stored references. |
| Workspace launch shortcut | Configure workspace terminal → choose PowerShell, VS Code or WSL and folder. Launch explicitly via Commands. Windows only, app must be installed; no arbitrary imported executable or command. |
| Network folders | UNC and Windows remote/unknown drives use a bounded background probe (4 seconds, max two outstanding). On failure, previous navigation remains or restored folder is disabled; reconnect, retry, or switch workspace. |

Important boundaries: same-volume regular files only for the transaction journal (no overwrites, no cross-volume or directory undo). For same-drive folder moves, cut items and use **Move cut folders (same drive, no journal)**, explicitly confirming no undo. Use the existing Organizer for reviewed cross-drive regular-file moves. Copies are not reversible by the journal. Interrupted operations may leave both copies, or a journal record requiring inspection; Folio never deletes a conflicting original to resolve it. Existing local journal remains local and is deliberately not imported or executed from metadata backups. The general session/complete backup contains collections, mappings, and workspace split/launch settings; the Productivity rules & path mappings scope imports/exports only those two rule lists. Workspace-scoped backups retain split and launch settings.

Network probes are not cancellation of underlying OS I/O; SMB may still stall after a successful probe, particularly for native Qt directory loading, or when a mapping becomes unavailable mid-operation. No guarantee of zero UI latency on all network paths. Linux local GUI tests and mocked probe failures are not substitutes for testing a disconnected corporate Windows share.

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

The Windows workflow runs state and offscreen UI tests, packages and smoke-tests the executable, and records a benchmark. To release a new version:

1. Update `folio/__init__.py` to the intended version (e.g. `0.4.1`).
2. Either push a commit to `main` with the exact title `release: v0.4.1`, or use **Actions → Windows build → Run workflow** and enter `v0.4.1`. An empty input runs build/tests without releasing.
3. The workflow validates that the requested tag matches the packaged benchmark version, checks the EXE and required Python/Qt runtime files, commits the complete portable directory to a release-only commit, and pushes the new tag.

The tag stores the app directory under `binaries/win-x64`; the separate Release asset is a ZIP. The binary commit is not pushed to `main`, no Git LFS or Release download is needed to clone the tag, and an existing version tag is never overwritten.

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
| Ctrl+P | Toggle preview |
| Ctrl+Shift+P | Open PowerShell in the active folder |
| Ctrl+Shift+C | Context Center |
| Ctrl+Shift+S | Capture workspace and selected references |
| Ctrl+Shift+D | Living Documents |
| Ctrl+Alt+P | Command palette |
| Ctrl+Alt+S | Split view |
| Ctrl+Alt+R | Batch rename |
| Ctrl+Shift+H | Folio Coach |
| F1 | All shortcuts |

## Data and recovery

Windows uses `%LOCALAPPDATA%\Folio\session.json`, preserving the original WPF version's JSON schema; old group colors are added automatically. Linux uses `~/.local/share/Folio/session.json`. Each state mutation saves with an atomic replacement and fsync. A previous valid state is retained in `session.json.bak`; a lock prevents multiple instances writing concurrently. Sudden power loss can still lose the newest mutation. Exports contain local paths and should be shared carefully.

## Current limitations and testing

- Not yet a complete Windows Explorer replacement.
- Drag tabs onto chips to join; drag onto another tab to adopt its group, or onto the empty end of the strip to detach. Drag group chips as blocks. Click a chip to collapse/expand; right-click for settings.
- File copy/move conflicts stop instead of overwriting. Multi-file operations may partially complete. Same-volume regular-file moves and renames support guarded journal undo; copy, recycle, folder moves and cross-volume moves are not covered by this journal.
- UI tests run headlessly and the packaged executable is smoke-tested. CI also publishes a synthetic benchmark; a real Windows VM run is still needed for machine-specific results.
- Python/Qt Widgets source runs on Linux where the required platform libraries are installed; portable Linux distribution is not yet published.

## Dependencies

PySide6 Essentials and its Qt libraries are provided under their upstream license terms (including applicable LGPL/GPL licensing); the portable layout keeps Qt shared libraries separate from the executable. Python, PyInstaller and Send2Trash retain their respective upstream licenses. See their respective projects for license texts and source availability. The software itself currently has no separately declared source license.

## Performance and appearance (0.3)

- Light/dark themes, compact sidebar, collapsible color chips, and toggleable preview.
- Reuse unchanged tab/sidebar widgets and cached directory indexes without restarting root population on tab switches; debounce filtering and preview requests.
- Markdown previews read at most 100 KB on a background worker; stale results are discarded.
- Avoid costly custom directory icons. Qt Widgets raster rendering does not require a dedicated GPU.
- Identical session snapshots are not rewritten, but each real state change is still persisted atomically.

Benchmark the installed portable app on your VM, using an isolated temporary 5,000-file fixture:

```powershell
.\Folio.exe --benchmark benchmark-local.json --software-rendering
```

The benchmark report records entrypoint-to-window, entrypoint-to-directory-ready, resident/working-set and peak memory, tab-switch median/p95, and environment details. Fixture creation and OS process loader time are excluded from startup measurements. CI uses offscreen rendering; for actual VM results run the command interactively on the VM with its normal display. The report is also published with each release. These synthetic measurements do not guarantee network-folder performance.

## Desktop Inbox & Organized Library (0.4)

Open **Organize** or press **Ctrl+Shift+O**. The default inbox is the OS Desktop (including redirected Desktop locations); you can explicitly scan the active folder or browse another folder. Only immediate entries are listed; existing Documents folders are untouched unless you explicitly pick them.

1. Choose a separate storage root, suggested `D:\Folio Library` if D: is available. No automatic fallback to C:.
2. Scan: filename, extension, age and size provide local-only suggestions. No file text is read for classification.
3. Review recent items and folders (kept in place by default), manually assign categories or a project name, and protect private files/folders. Manual classifications are saved locally.
4. Check files individually; "Select old suggestions" only checks non-recent, higher-confidence candidates and excludes ambiguous text files. No automatic move/delete.
5. Review the full proposed paths and confirm. Verified copies are made before original files are removed; existing names are never overwritten. Partial failures retain originals and are noted in the local batch history.
6. Use History / Undo to restore unchanged moved files if original paths are vacant. No overwrite. Interrupted operations or duplicates may require manual review.

Suggested folder structure:
```text
D:\Folio Library
  01_Work/
    Meetings/YYYY/YYYY-MM/
    Projects/<project name>/
    Working_Notes/
  02_Logs/YYYY/YYYY-MM/
  03_Temporary/YYYY/YYYY-MM/
  04_Reference/
  05_Personal/
  06_Media/
  99_Archive/
```

Pin categories creates these base directories and adds them to Quick Locations. Unknown files stay in the virtual Review view; folders are never bulk-moved. Log and temporary categories are never automatically deleted.

**Credentials:** filename-based protection covers suspected password, credential, token and key files and manually protected paths/descendants. This is a heuristic, not a secure vault or guaranteed detection; arbitrary text filenames may contain secrets. The organizer excludes ambiguous text files from bulk selection and suppresses normal preview for recognized protection. Move plaintext credentials into a company-approved password manager using your organization's approved process, never into an unencrypted archive. No credentials or contents are sent anywhere. Local settings and move history contain filenames and paths; they are separate from workspace JSON export. A verified move computes a local file hash only for explicitly selected files. Destination permissions are inherited; use an authorized, appropriately secured directory. This tool is not a credential manager or a full backup system.

The D-drive choice, all file selections and actual moves occur on the user's machine; nothing is reorganized remotely.

## Living Documents (0.5)

Open **Living Docs** (Ctrl+Shift+D), or right-click a file and choose **Create next version** / **Create next occurrence**. Register an existing source file in a document family, or register existing historical versions in that family. Files are not renamed or moved by registration.

### Scenario A — repeated presentation reviews

1. Register `Architecture_20261211_v1.3.pptx` as a **Version only** family. Folio suggests the name, date and version from its filename; verify them.
2. Choose a naming template such as `{name}_{date}_{version}`.
3. Select **Next version**, choose Minor, Major or Patch and the naming date, optionally enter review notes, and preview the exact destination.
4. Create the copy. For example, the next minor revision on December 13 becomes `Architecture_20261213_v1.4.pptx`. The original is retained. Optionally open the new copy in PowerPoint.
5. Use **Review status / notes** to mark Draft, Ready for Review, Under Review, Revision, or Approved, with a timestamped event history.

### Scenario B — weekly meetings (with revisions per meeting)

1. Register last week's document, e.g. `Weekly_20261207_v1.2.pptx`, as a **Weekly** family. Confirm the occurrence date and version.
2. Choose **Next occurrence**. Folio proposes December 14 and copies the highest ready version from the latest occurrence to `Weekly_20261214_v1.0.pptx`.
3. Use **Next version** on the new occurrence to produce `Weekly_20261214_v1.1.pptx`, keeping the same meeting date.
4. Expand/collapse each meeting occurrence in the family tree. Each has independent versions and review status. Use Daily, Weekly, Biweekly, Monthly or Custom days; override the proposed date for holidays or rescheduled meetings.

A due/overdue date appears in the family panel; documents are never created automatically. There are no background operating-system reminders in this release.

### Naming templates

| Template | Example |
|---|---|
| `{name}_{date}_{version}` | Weekly_20261214_v1.0.pptx |
| `{name}_{date_iso}_{version}` | Weekly_2026-12-14_v1.0.pptx |
| `{name}_{week_year}_W{week}_{version}` | Weekly_2026_W51_v1.0.pptx |
| `{name}_{date}` | Weekly_20261214.pptx |
| `{name}_{version}_{status}` | Proposal_v1.4_Draft.pptx |

Additional tokens: `{year}`, `{time}`. The extension is preserved automatically. Include enough tokens to keep different occurrences and revisions distinct; Folio refuses a collision.

All metadata reside locally in `living-documents.sqlite3` next to the session file. Copies are created without overwriting, verified by SHA-256 and recorded as ready only after validation. An interrupted/failed copy is marked incomplete; manually inspect the destination before forgetting the metadata record. Use **Relink moved file** if an existing version was moved. No content is uploaded. This is a file-copy and review-history tool, not a PowerPoint editor or automatic document comparison service. Do not register credentials or put them in review notes. Version 0.6 unified Complete backup includes the separate document-family metadata.


## PowerShell Here (0.5.1)

On Windows, click **PowerShell** next to the address bar or press **Ctrl+Shift+P** to launch a new PowerShell console with the active tab's directory as its working directory. Right-click a folder and choose **Open PowerShell here** to open that folder; a file uses its parent folder. Empty space uses the current tab.

Folio prefers an installed PowerShell 7 (`pwsh.exe`), falling back to Windows PowerShell (`powershell.exe`). No administrator elevation or shell command interpolation is used; paths are passed directly as the child process working directory. Existing PowerShell profiles are loaded normally and can override that directory. If PowerShell or the folder is unavailable, Folio shows an error instead of opening an unrelated location. The feature is Windows-only; no background shell is started.

## Context Center (0.6)

Open **Context** or press **Ctrl+Shift+C**. The center is a local, virtual view of work references; normal folder browsing remains unchanged.

| Feature | How to use |
|---|---|
| Context Lens | Choose a workspace, add files/folders or use the file-manager right-click action. Add the same record to other workspaces without duplicating the file. |
| File Intent | Select a reference → File intent / Future Me. Record why it matters, next action, tags and review date. |
| File Lifecycle | Choose Inbox, Active, Waiting, Reference or Archived; filter without moving files. |
| Focus Mode | Select relevant rows → Focus selected. Only the selected references display within the lens; End focus restores the full collection. Saved per workspace. |
| Workspace Time Machine | Timeline saves changed workspace context on workspace changes and normal close. Capture milestones, compare one snapshot with current or select two snapshots, then restore as new or replace active after confirmation. |
| Context Capture | Ctrl+Shift+S saves the current workspace and selected main-view references as a named snapshot. Export capture as a portable workspace bundle. |
| Smart Inbox Radar | Browse Desktop or another folder and scan local filename/age metadata; see old items, review items and protected files. No background disk indexing. |
| File Family | Expand similar-name candidates in Radar; choose files and explicitly compare local SHA-256 hashes for exact duplicates. No automatic deletion or version authority. |
| File Relationships | Link two explicit references using a relation label. Select a relationship to see its local graph. |
| Future Me | Save a message and optional review date. Preview shows the note; the main file manager shows it once per run before opening the file. Filter due/overdue notes in Lens. |

Snapshots restore tabs, groups, reference membership and focus, not historical file bytes or old note text. Up to 60 snapshots / 2 MiB snapshot data are retained; removed workspace snapshots can be shown in the all-workspace timeline. File references remain in their physical locations; use Relink if an existing document moves. Focus is a virtual lens, not a global Windows filter. No AI service, full-disk index, autonomous file changes, or system notification service is needed. Protected paths and credentials remain excluded from context registration and file hashing.

## Unified Import / Export (0.6)

The top-level **Export** and **Import** controls share one scope selector:

- **Complete backup (all modules):** session, workspaces, groups, bookmarks, Quick Locations, theme, Context Center records and snapshots, Living Documents (including review events), Organizer settings and move history.
- **Current workspace:** workspace configuration plus its current references, focus and relationships between included files. Imported as a new workspace; existing path metadata is reused.
- **Context Center metadata** / **Living Documents metadata** / **Organizer settings & history:** separate module restore scopes, with a versioned JSON envelope. Context workspace mappings use stable IDs or unique matching names where possible.
- **Workspace session (legacy JSON)**, **Tab groups**, **Bookmarks**, **Quick Locations:** original JSON formats remain readable. Legacy partial exports do not include unrelated module metadata.

Choose the corresponding scope on import. New-format restoration validates and stages data first, saves a `pre-import-*.json` complete recovery bundle next to the session, and rolls back applied metadata replacements on ordinary errors. A complete backup replaces settings in the selected scope; it does not move or delete real files. The imported Organizer move history is preserved as a read-only archive (no Undo on imported records), and existing local move history stays intact. Use a trusted backup, because metadata may contain paths and private notes. Backups are local, unencrypted JSON, limited to 16 MiB; they are not file-content backups and cannot restore deleted files. Cross-machine paths may need relinking. A sudden power loss during multi-file restore may require the pre-import recovery bundle.


