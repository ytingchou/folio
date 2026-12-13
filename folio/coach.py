"""Local goal matching and just-in-time coaching. No network or file-content access."""
from __future__ import annotations
import re
import time
from dataclasses import dataclass

@dataclass(frozen=True)
class Lesson:
    id:str
    target:str
    en:str
    zh:str
    keywords:str
    steps_en:tuple
    steps_zh:tuple
    safety_en:str=""
    safety_zh:str=""

LESSONS=(
Lesson("start","main","Get started with workspaces","開始使用：工作區與分頁","new beginner first workspace tab bookmark quick location start path folder shortcut 新手 開始 工作區 分頁 資料夾 書籤 快速位置 快捷鍵",
("Create a workspace with + next to WORKSPACES or Ctrl+Shift+W.","Press Ctrl+L, enter a folder path and press Enter. Ctrl+T creates another tab.","Select a tab and click New group; drag other tabs onto the colored chip. Click a chip to collapse it.","Use + next to BOOKMARKS or QUICK LOCATIONS, then double-click a saved location. Ctrl+P toggles preview."),
("按 WORKSPACES 旁的 +，或 Ctrl+Shift+W 建立工作區。","Ctrl+L 輸入資料夾路徑，按 Enter；Ctrl+T 新增分頁。","選擇分頁後按 New group，將其他分頁拖入彩色群組；點群組可收合。","在 BOOKMARKS 或 QUICK LOCATIONS 旁按 +，儲存常用路徑；Ctrl+P 切換預覽。")),
Lesson("lens","context:0","See the same files in different contexts","Context Lens：同檔案、多工作情境","context lens virtual collection same desktop add files references project links empty context 檔案 加入 虛擬 清單 桌面 同時 多個 工作 情境 無檔案 空白",
("Select files in the main file view, then open Context (Ctrl+Shift+C).","Choose a workspace and click Add file-manager selection, Add files, or Add folder.","Select references and choose Add to another workspace to reuse them.","Use Open or Reveal in Folio to access the original path."),
("在主畫面選取檔案，開啟 Context（Ctrl+Shift+C）。","選擇 Workspace，按 Add file-manager selection、Add files 或 Add folder。","選取參考檔案後，按 Add to another workspace，即可在其他工作區共用。","按 Open 或 Reveal in Folio 回到原始檔案路徑。"),"A lens is a reference list, not a copy or a physical folder.","Lens 是虛擬參考清單，不會複製或搬移檔案。"),
Lesson("intent","context:0","Remember why a file matters","File Intent：記住檔案存在的理由","intent why next action status tags review date reminder notes what for forgotten 檔案 用途 理由 忘記 下一步 待辦 標籤 檢視 日期",
("Add a file to a lens and select its row.","Click File intent / Future Me. Record why you kept it, next action, tags and optional review date.","Example: query-result.xlsx — compare old and new query output; review next Friday.","Filter by Due / overdue or search its tags."),
("先將檔案加入 Lens，選取該列。","按 File intent / Future Me，記錄用途、下一步、標籤與檢視日期。","例如：query-result.xlsx，用於比較新舊查詢結果；下週五檢視。","選擇 Due / overdue 或搜尋標籤，找回待辦。"),"Do not store passwords in notes.","不要將帳密記在筆記中。"),
Lesson("lifecycle","context:0","Track the lifecycle of a file","File Lifecycle：管理工作狀態","lifecycle inbox active waiting reference archived state filter progress status 生命週期 狀態 等待 參考 歸檔 封存 進度",
("Select a lens file → File intent / Future Me.","Set Inbox, Active, Waiting, Reference or Archived according to its current purpose.","Use the lifecycle filter to see only files in that stage.","Change the status as work progresses; the original path stays the same."),
("選取 Lens 中的檔案，再按 File intent / Future Me。","依用途設定 Inbox、Active、Waiting、Reference 或 Archived。","用生命週期篩選器只看指定狀態。","工作有新進度時更新狀態，原始路徑不必改動。"),"Archived is metadata, not a move or deletion.","Archived 只是標記，不會搬移或刪除。"),
Lesson("focus","context:0","Work on only the relevant files","Focus Mode：只看眼前的工作",
"focus distraction hide related unrelated ADHD concentrate pause resume filter too many 專注 干擾 太多 隱藏 不相關 暫停 回復",
("Open Context → Lens + Focus and choose your workspace.","Select just the files needed for this task (Ctrl or Shift for several rows).","Click Focus selected; only those references remain visible in the lens.","Click End focus to return to the full collection. Focus state is saved per workspace."),
("開啟 Context → Lens + Focus，選擇工作區。","用 Ctrl 或 Shift 多選這項任務真正需要的檔案。","按 Focus selected，Lens 只顯示這些參考檔案。","按 End focus 恢復完整清單；專注集合會依 Workspace 保存。"),"Focus affects the virtual lens, not the Windows desktop or normal file browser.","專注模式只影響虛擬 Lens，不會改動 Windows 桌面或正常檔案清單。"),
Lesson("timeline","context:1","Restore a previous work session","Workspace Time Machine：回到先前工作現場","timeline time machine snapshot restore recover yesterday session compare history lost tabs restart 時光機 快照 工作現場 回復 還原 比較 昨天 遺失 歷史",
("Open Context → Timeline + Capture. Changed sessions are automatically captured on workspace switch and normal close.","Select a snapshot to compare with the current workspace; select two to compare them.","Click Restore as new workspace to keep your current state intact; Replace active workspace requires confirmation.","Use Show all workspaces to find captures from removed workspaces."),
("開啟 Context → Timeline + Capture。切換工作區及正常關閉時會自動保存變更的快照。","選一個快照和目前比對，或多選兩個快照互相比對。","建議按 Restore as new workspace 保留現在狀態；Replace active workspace 需要確認。","勾選 Show all workspaces，可找到已移除工作區的快照。"),"Snapshots restore work context, not historical file contents.","快照恢復工作情境，不還原歷史檔案內容。"),
Lesson("capture","context:1","Capture and hand off a work context","Context Capture：一鍵保存、交接工作",
"capture save context milestone handoff share export workspace incident handover 交接 保存 現場 里程碑 匯出 快照 共享 同事",
("Select relevant files in the main view; press Ctrl+Shift+S and name the capture.","Open Context → Timeline + Capture and select the capture.","Click Export capture to create a workspace metadata bundle.","On another machine, Import → Current workspace creates a new workspace; relink missing paths."),
("在主畫面選取相關檔案，按 Ctrl+Shift+S 並命名快照。","開啟 Context → Timeline + Capture，選取快照。","按 Export capture，匯出工作區 Metadata。","另一台電腦使用 Import → Current workspace 匯入成新工作區，必要時重新連結路徑。"),"A capture contains paths and notes, not file bytes; inspect before sharing.","快照包含路徑及筆記，不包含實體檔案；分享前請檢查。"),
Lesson("radar","context:2","Find old or unclassified files","Smart Inbox Radar：找出待處理檔案","radar desktop clutter old unclassified log temporary scan age inbox 桌面 雜亂 堆積 舊 未分類 雷達 掃描 暫存",
("Open Context → Inbox Radar + File Families.","Choose Desktop or Browse; click Scan. The scan reads only local names, age and size.","Review old items, unclassified files and protected candidates; add useful references to a lens.","To physically organize files, open Organize and confirm an explicit move plan."),
("開啟 Context → Inbox Radar + File Families。","選 Desktop 或 Browse，按 Scan；只掃描本機名稱、日期及大小。","檢查舊檔、未分類檔與受保護候選，將有用的參考檔加入 Lens。","若確定要實體整理，使用 Organize，確認搬移計畫。"),"No background whole-disk scan or automatic removal.","不會背景掃描全磁碟，也不會自動刪除。"),
Lesson("family","context:2","Find likely versions and duplicates","File Family：找出檔案家族與重複檔",
"family duplicate same report final revised versions hash candidate collapse similar SHA256 重複 相似 家族 最終版 版本 查重 比較 雜湊",
("Scan a folder using Inbox Radar + File Families.","Expand a candidate family (e.g. Report, Report_v2, Report_final). Latest modified is not necessarily the authoritative version.","Select two or more actual file rows and click Compare selected file hashes. Confirm local reading to verify identical bytes.","Keep or organize files manually; Folio never deletes a candidate automatically."),
("在 Inbox Radar + File Families 掃描資料夾。","展開候選家族（如 Report、Report_v2、Report_final）；最新修改不代表正確版本。","選取至少兩個實際檔案列，按 Compare selected file hashes 並確認本機讀取，才能驗證內容是否完全相同。","自行決定保留或整理，Folio 不會自動刪除候選。"),"Exact comparison reads selected file bytes locally; protected paths are excluded.","精確比對會在本機讀取選定檔案，受保護路徑排除。"),
Lesson("relations","context:3","Link related files across folders","File Relationships：建立檔案關聯地圖","relation graph relationship link associate source test spec evidence 關聯 地圖 連結 證據 規格 測試",
("Add both files to a context lens first.","Open Context → Relationships. Choose From and To in the two dropdowns.","Enter a relationship such as validates, describes or depends on; click Link files.","Select a relationship in the table to view its graph. Remove selected relationship removes metadata only."),
("先把兩個檔案都加入 Context Lens。","開啟 Context → Relationships，在兩個下拉選單選取檔案。","輸入關聯，例如 validates、describes 或 depends on，按 Link files。","選取關聯列即可查看圖；Remove selected relationship 只移除關聯資料。")),
Lesson("future","context:0","Leave a reminder for your future self","Future Me：下次開檔時提醒自己",
"future me memo reminder message warning open later self recall 備忘 提醒 以後 未來 下次 開啟 留言 記得",
("Select a lens file → File intent / Future Me.","Write a Message to future me, and optionally a Review date.","The main Quick Look pane shows the note; opening that file through Folio shows the message once per run.","Find due dates in the lens's Due / overdue filter. Edit or clear the memo when resolved."),
("選取 Lens 檔案，按 File intent / Future Me。","輸入 Message to future me，並可設定 Review date。","主畫面的 Quick Look 會顯示筆記；透過 Folio 開啟檔案時，每次程式執行會提醒一次。","透過 Due / overdue 找到待檢視項目，解決後編輯或清除備忘。"),"This is a local reminder, not a background OS notification.","這是程式內提醒，不是背景系統通知。"),
Lesson("versions","living","Create the next review version","Version Flow：主管 Review 後建立下一版",
"version review boss presentation powerpoint proposal revision minor major patch duplicate copy filename naming collision 檔名 版本 簡報 老闆 主管 審核 複製 修改 同名 衝突",
("Select an existing document, right-click Living Documents or open Living Docs, then New family.","Choose Version only; verify family name, initial version and filename template ({name}_{date}_{version}).","Select a registered version → Next version; choose Minor / Major / Patch, date and notes.","Review the exact destination, click Create copy. The original stays untouched; use Review status / notes to record feedback."),
("選取既有文件，右鍵 Living Documents 或開啟 Living Docs，再按 New family。","選 Version only，確認系列名稱、初始版本及命名模板（{name}_{date}_{version}）。","選既有版本 → Next version，設定 Minor／Major／Patch、日期與筆記。","核對新檔名後按 Create copy；原檔保留，再用 Review status / notes 記錄主管回饋。"),"If the destination exists, change the date/template/version or register the existing copy; never overwrite.","若同名檔已存在，請調整日期／模板／版本或登錄既有副本，不會覆寫。"),
Lesson("recurring","living","Create next week's meeting document","Recurring Documents：複製下一期例行會議",
"recurring weekly meeting weekly report monthly daily next occurrence schedule date copy last template date version 星期 每週 例會 會議 下一期 上次 簡報 週期 月報 日期",
("Register last meeting's document as a family, choose Weekly (or another cadence), confirm its actual occurrence date.","Select the family and click Next occurrence; check the proposed next date, edit it if rescheduled.","Create copy: the latest ready occurrence/version is the source; the new occurrence starts at v1.0.","For a manager revision of the new meeting, use Next version, keeping the meeting date."),
("將上次會議文件登錄成 Family，選 Weekly（或其他週期），核對會議日期。","選系列後按 Next occurrence，確認下次日期；遇延期可調整。","按 Create copy，複製最近一期的最新 ready 版本，新一期從 v1.0 開始。","這一期需要給主管修改時，使用 Next version，同一次會議日期不變。"),"No documents are generated automatically; due status is only a prompt.","不會自動產生文件；到期提示僅供參考。"),
Lesson("organize","organizer","Organize files safely into a library","Desktop Organizer：安全整理桌面至 D 槽",
"organize desktop d drive classification move check unchecked protected credentials password undo restore destination folder scan review 整理 桌面 D槽 分類 搬移 勾選 帳密 受保護 還原 撤銷 目的地",
("Open Organize (Ctrl+Shift+O), choose Desktop/current folder, then a separate library root.","Click Scan; review suggested classes. Choose categories and Pin categories if you want Quick Location shortcuts.","Check only approved files, click Review & move checked files, inspect detailed paths and confirm.","For an eligible unchanged moved file, History / undo can restore it. Protected and ambiguous text files require review."),
("開啟 Organize（Ctrl+Shift+O），選 Desktop 或目前資料夾，再選獨立 Library 路徑。","按 Scan 檢查分類建議；設定類別，若要建立快速位置可按 Pin categories。","勾選確定要整理的檔案，按 Review & move checked files，檢查詳細路徑後確認。","符合條件且未修改的檔案可在 History / undo 復原；帳密與不明文字檔需特別檢查。"),"Never archive plaintext credentials. Use your approved password manager. No automatic move/delete.","明文帳密應使用核准的密碼管理器；不會自動搬移或刪除。"),
Lesson("backup","backup","Back up and restore all metadata","統一備份：完整匯出／匯入",
"backup export import restore json scope mismatch invalid settings lost migration computer complete backup metadata 匯出 匯入 備份 還原 設定 失敗 格式 範圍 換電腦",
("Click Export → Complete backup (all modules) to save all metadata, or choose Current workspace for a handoff.","Keep the JSON somewhere private. It can contain file paths and notes.","Click Import and select the same scope as the export. New-format restore creates a pre-import recovery file.","If import fails, verify the scope, backup version and 16 MiB limit. Imported move history is read-only."),
("按 Export → Complete backup (all modules) 匯出全設定，交接則選 Current workspace。","JSON 可能有私人路徑與筆記，請私下保存。","按 Import 選與匯出相同的範圍；新格式還原前會自動建立復原備份。","若匯入失敗，檢查範圍、備份版本及 16 MiB 上限；匯入的搬移歷史為唯讀。"),"Metadata only; not an encrypted backup or a backup of actual files.","僅保存 Metadata，不是加密備份，也不備份實體檔案。"),
Lesson("shell","shell","Open PowerShell in a folder","PowerShell Here：開啟目前資料夾的終端機",
"powershell pwsh terminal shell prompt command cwd open folder 找不到 終端機 指令 命令 路徑",
("Navigate to a folder and click PowerShell beside the address bar, or Ctrl+Shift+P.","Right-click a folder → Open PowerShell here. For a file, its parent folder is used.","PowerShell 7 is preferred; Windows PowerShell is the fallback.","If it fails, verify the directory exists and PowerShell is available. No elevation is requested."),
("切換到資料夾後按路徑列旁的 PowerShell，或 Ctrl+Shift+P。","右鍵資料夾 → Open PowerShell here；檔案則使用上層資料夾。","優先使用 PowerShell 7，其次 Windows PowerShell。","若失敗，檢查路徑及 PowerShell 是否存在；不需管理員權限。")),
Lesson("navigation","main","Find a folder or clear a filter","找不到資料夾或檔案？",
"folder unavailable path invalid not found no results search filter missing location failed 目錄 找不到 路徑 不存在 搜尋 無結果 篩選 錯誤",
("Press Ctrl+L and verify the full directory path, then Enter.","Use Quick Locations or Back / Up to return to a known folder.","If filtering yields no files, clear the filter and refresh (F5).","If a stored file was moved, use Relink in its Context or Living Documents entry."),
("按 Ctrl+L 檢查完整資料夾路徑，再按 Enter。","用 Quick Locations 或 Back／Up 返回已知資料夾。","若篩選後沒有檔案，清空搜尋框並按 F5。","若已登錄檔案被搬移，使用 Context 或 Living Documents 的 Relink。")),
)

LESSONS += (
Lesson("palette","palette","Find any command","命令面板：快速找到功能","command palette 快捷 命令 面板 功能 搜尋",
("Press Ctrl+Alt+P or click Commands.","Type a goal, command or workspace name; choose a result and press Enter or double-click."),
("按 Ctrl+Alt+P 或點 Commands。","輸入功能或工作區名稱，選擇結果後按 Enter 或雙擊。")),
Lesson("split","split","Compare two folders side by side","雙窗格：比較與搬移檔案","split dual pane compare copy move 雙窗格 比較 搬移 左右",
("Press Ctrl+Alt+S. Enter the second folder and click Go.","Select files on either side; use Copy or Move arrows. Review the destination.","Move uses the journal for same-volume regular files."),
("按 Ctrl+Alt+S，輸入第二個資料夾後按 Go。","選擇任一側的檔案，使用 Copy 或 Move 箭頭，確認目的地。","同磁碟一般檔案的 Move 會記錄復原紀錄。"),"Split copy/move supports regular files; no overwrite.","雙窗格複製／搬移支援一般檔案，不覆寫。"),
Lesson("rename","rename","Rename many files safely","批次重新命名：預覽新名稱","batch rename number prefix suffix replace 批次 改名 重新命名 編號",
("Select files and press Ctrl+Alt+R.","Enter prefix, suffix, find/replace text or sequential numbering.","Inspect proposed names. Confirm; conflicts stop before changes."),
("選取檔案，按 Ctrl+Alt+R。","輸入前綴、後綴、尋找取代或流水號。","檢查預覽後確認；名稱衝突會阻止操作。")),
Lesson("journal","journal","Undo a file move or rename","檔案操作紀錄：安全復原","journal undo transaction restore rename moved 復原 撤銷 搬移 操作紀錄",
("Open Commands → File journal.","Choose a batch and expand detailed status.","Confirm undo; only unchanged files with vacant original paths can be restored."),
("開啟 Commands → File journal。","選擇一批紀錄並展開詳細狀態。","確認復原，只能還原未改變且原位置未被占用的檔案。"),"Same-volume regular-file moves and renames only. No imported history is executable.","限同磁碟一般檔案改名／搬移；不執行匯入的歷史紀錄。"),
Lesson("collections","collections","Find files with a saved rule","智慧集合：儲存動態篩選規則","smart collection saved filter glob rule 智慧集合 篩選 規則",
("Open Commands → Smart collections → New rule.","Set a folder, filename glob (e.g. *.log) and recent days (0 = any).","Scan selected; double-click a result to navigate to its parent."),
("開啟 Commands → Smart collections → New rule。","設定資料夾、檔名規則（如 *.log）和最近天數（0 不限）。","按 Scan selected；雙擊結果開啟所在資料夾。"),"Only immediate regular files, up to 5000 entries; sensitive files excluded.","只掃描第一層一般檔案，最多 5000 筆，排除敏感檔。"),
Lesson("mapping","mapping","Map paths on another computer","路徑映射：跨電腦切換資料夾","mapping drive migration path alias 路徑映射 磁碟 不同 電腦",
("Open Commands → Path mappings.","Add original and replacement absolute folders.","Navigate to an old path; the longest matching prefix is replaced."),
("開啟 Commands → Path mappings。","新增來源與替代的絕對資料夾路徑。","導航至舊路徑時，會使用最長符合的路徑前綴替代。"),"Navigation only; no physical file moves or rewriting metadata.","僅影響導航，不搬移檔案或重寫中繼資料。"),
Lesson("quickaccess","quick-access","Import Windows Quick Access folders","匯入 Windows 快速存取","quick access explorer windows import 快速存取 匯入 檔案總管",
("Open Commands → Import Windows Quick Access.","Wait for Windows Shell to list exposed filesystem folders.","Confirm adding new locations to Folio Quick Locations."),
("開啟 Commands → Import Windows Quick Access。","等候 Windows Shell 列出可用資料夾。","確認新增至 Folio Quick Locations。"),"Windows only; Shell exposure may include recent folders, not just pins.","限 Windows；Shell 可能包含最近資料夾，不只釘選。"),
Lesson("terminal","terminal","Save a workspace launch shortcut","工作區終端機捷徑","workspace terminal vscode wsl shell 終端機 捷徑",
("Open Commands → Configure workspace terminal.","Choose PowerShell, VS Code or WSL and a starting folder.","Use Launch workspace shortcut explicitly when needed."),
("開啟 Commands → Configure workspace terminal。","選擇 PowerShell、VS Code 或 WSL 及啟動資料夾。","需要時手動使用 Launch workspace shortcut。"),"No arbitrary imported commands or automatic execution.","不執行任意匯入指令或自動啟動。"),
Lesson("network","main","Recover from an unavailable network folder","網路磁碟：斷線與逾時","network smb unc disconnected timeout share 網路磁碟 斷線 逾時",
("Wait for the bounded network check or switch to a local workspace.","Reconnect the mapped drive or VPN, then retry the address or F5.","Use Path mappings if your drive letter changed."),
("等候有限時間的網路檢查，或切換到本機工作區。","重新連接磁碟或 VPN 後，重試路徑或 F5。","磁碟代號變更可使用 Path mappings。"),"Successful probes cannot guarantee later OS/SMB requests won't stall.","檢查成功不保證後續 OS／SMB 請求不會延遲。"),
)

BY_ID={l.id:l for l in LESSONS}
TIPS={
 "invalid-path":("navigation","Folder unavailable. Check the path or use a saved location.","資料夾不存在或無法存取，請檢查路徑或改用快速位置。"),
 "no-results":("navigation","No visible matches. Clear the filter or check the current folder.","找不到符合項目，清空篩選或檢查目前資料夾。"),
 "no-context-selection":("lens","Select files first, or add them from Context Center.","請先選取檔案，或從 Context Center 新增。"),
 "import-error":("backup","Import failed. Check the backup scope and format before retrying.","匯入失敗，重試前請檢查備份範圍及格式。"),
 "shell-error":("shell","PowerShell could not start. Check its installation and folder path.","PowerShell 無法啟動，請檢查安裝與資料夾路徑。"),
 "focus-selection":("focus","Select one or more reference rows, then choose Focus selected.","請先選取一個或多個參考檔案列，再按 Focus selected。"),
 "intent-selection":("intent","Select a reference row before editing its intent.","請先選取一個參考檔案列，再編輯 Intent。"),
 "family-selection":("family","Expand a candidate group and select at least two actual file rows to compare.","展開候選家族，選取至少兩個實際檔案列才能比對。"),
 "relation-selection":("relations","Choose two different references and enter a relationship label.","選擇兩個不同的參考檔案，再輸入關聯名稱。"),
 "empty-lens":("lens","This workspace has no references yet. Add a file or folder to begin.","這個工作區還沒有參考檔案，先加入檔案或資料夾。"),
 "empty-family":("versions","Register an existing document to start its version history.","先登錄一份既有文件，就能開始管理版本。"),
 "copy-collision":("versions","The proposed name is unavailable. Change the date/template/version; the source is safe.","目前建議檔名無法使用，請調整日期、模板或版本；原檔未受影響。"),
 "organizer-selection":("organize","Choose a library root and check approved file rows before moving.","請先選擇 Library 路徑並勾選確認過的檔案列。"),
 "version-plan":("versions","Check the source file, naming date and version before creating the copy.","請檢查來源檔案、命名日期與版本後再建立副本。"),
 "recurrence-plan":("recurring","Check the source occurrence and next date before creating the copy.","請確認來源期別與下一次日期後再建立副本。"),
 "recurring-mode":("recurring","Use a recurring family, not Version only, to create the next meeting.","要建立下一次會議，需選週期性 Family，而不是 Version only。"),
 "rename-selection":("rename","Select regular files first, then open Batch rename.","先選取一般檔案，再開啟批次改名。"),
 "rename-conflict":("rename","Choose distinct unused names; review the preview.","請設定不同且尚未使用的名稱，並檢查預覽。"),
 "split-selection":("split","Select files on the source pane before pressing an arrow.","先在來源窗格選擇檔案，再按箭頭。"),
 "operation-failed":("journal","Check the local journal for partial moves and recovery options.","請查看本機操作紀錄，了解部分完成及復原選項。"),
 "journal-empty":("journal","No local file transactions yet. Rename or move regular files to begin.","尚無本機交易紀錄，可從一般檔案改名或搬移開始。"),
 "collection-empty":("collections","Create a saved rule before scanning.","先建立智慧集合規則再掃描。"),
 "mapping-invalid":("mapping","Both original and replacement folders must be absolute paths.","來源及替代資料夾都必須是絕對路徑。"),
 "quick-error":("quickaccess","Windows Shell could not enumerate Quick Access. Add locations manually if needed.","Windows Shell 無法列出快速存取，必要時手動新增位置。"),
 "terminal-unset":("terminal","Configure a workspace launch shortcut first.","請先設定此工作區終端機捷徑。"),
 "network-offline":("network","Network path unavailable. Reconnect or switch to another folder; retry when ready.","網路路徑無法使用，請重新連線或切換資料夾，再重試。"),
}

def search(query):
    query=query.strip().casefold()
    if not query:return list(LESSONS)
    tokens=[x for x in re.split(r"[^\w\u4e00-\u9fff]+",query) if x]
    hints={
      "recurring":r"下[週周]|上[週周]|每[週周月]|例會|週會|下次會議|weekly|recurring|monthly|next meeting",
      "versions":r"主管|老闆|review後|next version|major|minor|patch|新版本",
      "timeline":r"(?:恢復|還原|找回|忘記|上次|昨天|之前).*(?:分頁|工作區|工作現場)|restore.*(?:tabs|workspace)|time machine",
      "organize":r"整理.*桌面|桌面.*整理|搬.*d槽|分類.*檔案|organize.*desktop",
      "backup":r"匯入|匯出|備份|backup|export|import",
      "focus":r"專注|focus mode|hide unrelated",
      "family":r"重複檔案|相似檔案|duplicate files|exact duplicate",
      "capture":r"交接|保存.*現場|capture.*workspace|handoff",
      "future":r"下次.*提醒|未來.*自己|future me",
      "relations":r"檔案關聯|關聯地圖|relationship graph",
      "shell":r"powershell|終端機",
      "palette":r"命令面板|command palette",
      "split":r"雙窗格|split view|side by side",
      "rename":r"批次.*改名|batch rename|批次.*命名",
      "journal":r"撤銷|復原.*搬移|undo.*(?:rename|move)|操作紀錄",
      "collections":r"智慧集合|smart collections|saved filter",
      "mapping":r"路徑映射|path mapping|磁碟代號",
      "quickaccess":r"快速存取|quick access",
      "network":r"網路磁碟|斷線|network drive|smb|timeout",
      "terminal":r"工作區.*終端機|workspace terminal|wsl",

    }
    scored=[]
    for n,lesson in enumerate(LESSONS):
        title=(lesson.en+" "+lesson.zh).casefold()
        terms=lesson.keywords.casefold().split()
        # Rank exact phrases and partial Chinese intent matches, not raw file names/content.
        score=(12 if query in title else 0)+(18 if lesson.id in hints and re.search(hints[lesson.id],query) else 0)
        for t in tokens:
            if len(t)<3 and t.isascii():continue
            score+=5 if t in title else 0
            score+=sum(3 if t==k else 1 if (t in k or (len(k)>=2 and k in t)) else 0 for k in terms)
        if score:scored.append((-score,n,lesson))
    return [l for _,_,l in sorted(scored,key=lambda x:(x[0],x[1]))]

class CoachPolicy:
    def __init__(self,cooldown=180):
        self.cooldown=cooldown;self.last={};self.dismissed=set()
    def allow(self,event,enabled=True,now=None):
        if not enabled or event not in TIPS or event in self.dismissed:return False
        now=time.monotonic() if now is None else now
        if event in self.last and now-self.last[event]<self.cooldown:return False
        self.last[event]=now;return True
    def dismiss(self,event):
        if event:self.dismissed.add(event)
