# Starts the official run once, without anyone at the PC. Meant for its own conhost window (see windows/PROGRESS.md).
#   conhost.exe pwsh.exe -NoProfile -NoExit -ExecutionPolicy Bypass -File windows\scripts\auto_official_run.ps1 [-DryRun]
# -DryRun closes nothing, does not start the benchmark, uses short waits and writes only to the temp folder.
param([switch]$DryRun)

$ErrorActionPreference = 'Stop'
$Root = 'D:\vm-vs-docker-windows'
$Python = 'C:\Python315\python.exe'
$Apps = 'Code', 'claude', 'chrome', 'msedge', 'slack', 'Notion', 'Notion Calendar'     # exact names; Docker Desktop is not here
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
if ($DryRun) { $Out = Join-Path $env:TEMP 'auto-official-dryrun'; $Shots = $Out; $W1, $W2, $W3 = 3, 2, 3 }
else { $Out = "$Root\windows\metadata\auto-official-run"; $Shots = "$Root\screenshots\windows"; $W1, $W2, $W3 = 60, 30, 300 }
$Marker = "$Out\STARTED-ONCE.txt"
$Log = "$Out\console-$Stamp.txt"
New-Item -ItemType Directory -Force $Out, $Shots | Out-Null
Set-Location $Root

Add-Type -ReferencedAssemblies System.Drawing.Common, System.Drawing.Primitives, System.Collections, System.Linq, System.Runtime, System.Private.Windows.GdiPlus, System.Private.Windows.Core -IgnoreWarnings -WarningAction SilentlyContinue -TypeDefinition @'
using System; using System.Drawing; using System.Linq; using System.Runtime.InteropServices;
public static class Win {
  struct R { public int L, T, Rt, B; }
  delegate bool E(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] static extern bool EnumWindows(E e, IntPtr p);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
  [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out R r);
  [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
  [DllImport("user32.dll")] static extern IntPtr SetProcessDpiAwarenessContext(IntPtr c);
  [DllImport("kernel32.dll")] static extern IntPtr GetConsoleWindow();
  [DllImport("kernel32.dll")] static extern IntPtr GetStdHandle(int n);
  [DllImport("kernel32.dll")] static extern bool GetConsoleMode(IntPtr h, out uint m);
  [DllImport("kernel32.dll")] static extern bool SetConsoleMode(IntPtr h, uint m);
  public static int AskToClose(int[] pids) { int n = 0; EnumWindows((h, p) => { uint pid; GetWindowThreadProcessId(h, out pid); if (IsWindowVisible(h) && pids.Contains((int)pid)) { PostMessage(h, 0x10, IntPtr.Zero, IntPtr.Zero); n++; } return true; }, IntPtr.Zero); return n; }
  // Without this a mouse click in the window would freeze the output and with it the run.
  public static void NoQuickEdit() { uint m; var h = GetStdHandle(-10); if (GetConsoleMode(h, out m)) SetConsoleMode(h, (m & ~0x40u) | 0x80u); }
  public static string SnapSelf(string f) { SetProcessDpiAwarenessContext((IntPtr)(-4)); R r; var h = GetConsoleWindow(); GetWindowRect(h, out r); using (var b = new Bitmap(r.Rt - r.L, r.B - r.T)) { bool ok; using (var g = Graphics.FromImage(b)) { var dc = g.GetHdc(); ok = PrintWindow(h, dc, 2); g.ReleaseHdc(dc); } b.Save(f); return ok + " " + b.Width + "x" + b.Height; } }
}
'@

function Say($Text) { $l = "$(Get-Date -Format 'HH:mm:ss') [auto] $Text"; Write-Host $l -ForegroundColor Cyan; Add-Content $Log $l }
function Get-OpenApps { @(Get-Process -Name $Apps -ErrorAction SilentlyContinue) }

$Host.UI.RawUI.WindowTitle = if ($DryRun) { 'DRY RUN auto official run' } else { 'Official benchmark run (automatic)' }
[Console]::SetWindowSize([Math]::Min(125, [Console]::LargestWindowWidth), [Math]::Min(52, [Console]::LargestWindowHeight))
[Win]::NoQuickEdit()

if (Test-Path $Marker) { Say 'REFUSED: the automatic run was already started once. Nothing was done.'; return }
(Get-Process -Id $PID).PriorityClass = 'Normal'
Say "$(if ($DryRun) { 'DRY RUN: closes nothing, no benchmark. ' })Priority: $((Get-Process -Id $PID).PriorityClass)"
Say "Waiting $W1 s. Do not use the PC until FINISHED or STOPPED."
Start-Sleep $W1

$open = Get-OpenApps
Say "Open: $(($open.ProcessName | Sort-Object -Unique) -join ', ')"
if ($DryRun) { Say 'Dry run: would ask these to close normally, then force close the ones left.'; Start-Sleep $W2 }
else {
    if ($open) { Say "Close request sent to $([Win]::AskToClose([int[]]$open.Id)) windows" }
    Start-Sleep $W2
    for ($i = 0; $i -lt 3 -and ($left = Get-OpenApps); $i++) {
        Say "Force closing: $(($left.ProcessName | Sort-Object -Unique) -join ', ')"
        $left | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep 2
    }
    Say "Still open: $(((Get-OpenApps).ProcessName | Sort-Object -Unique) -join ', ')"
}

Say "Waiting $W3 s so Windows can settle."
Start-Sleep $W3
$mode = if ($DryRun) { '--apps' } else { '--run' }
Set-Content $Marker "$(Get-Date -Format o) run_benchmarks.py $mode started by auto_official_run.ps1"
Say "Starting run_benchmarks.py $mode, one time only."
$ErrorActionPreference = 'Continue'
& $Python "$Root\windows\scripts\run_benchmarks.py" $mode       # not piped, so Ctrl+C and the output work as usual
$code = $LASTEXITCODE
Say "Exit code $code (0 finished, 1 stopped or error, 3 start limit, 4 refused because an app is open). No rerun."

# The whole console text, exactly as shown, then the picture of this window.
$ui = $Host.UI.RawUI
$cells = $ui.GetBufferContents([System.Management.Automation.Host.Rectangle]::new(0, 0, $ui.BufferSize.Width - 1, $ui.CursorPosition.Y))
$lines = for ($y = 0; $y -lt $cells.GetLength(0); $y++) { (-join $(for ($x = 0; $x -lt $cells.GetLength(1); $x++) { $cells[$y, $x].Character })).TrimEnd() }
Set-Content $Log $lines
Start-Sleep 1
$shot = "$Shots\07a-official-run-window-$Stamp.png"
Say "Screenshot: $([Win]::SnapSelf($shot)) $shot"
Say 'Done. This window stays open.'
