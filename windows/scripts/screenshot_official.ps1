# Pictures of the official run's own files (screenshots 06 and 07). Starts nothing and changes no result.
#   pwsh -File windows\scripts\screenshot_official.ps1            opens one console window per picture
# Each window prints a command, then its real output, and saves a picture of itself only (not the desktop).
param([string]$Shot)

$Root = 'D:\vm-vs-docker-windows'
$Run = 'results\windows\windows-20261231-160907'
$Shots = [ordered]@{
    '06a-official-vm-sysbench-round2'     = "Get-Content $Run\run-02-VirtualBox-trial02-cpu.txt"
    '06b-official-docker-sysbench-round2' = "Get-Content $Run\run-02-DockerDesktop-trial02-cpu.txt"
    '06c-official-sysbench-all-rounds'    = "Select-String -Path $Run\run-*-cpu.txt -Pattern 'events per second|events \(avg' | ForEach-Object { '{0,-40}{1}' -f `$_.Filename, `$_.Line.Trim() }"
    '06d-official-vm-ab-c50-round2'       = "Get-Content $Run\run-02-VirtualBox-trial02-web-c50.txt"
    '06e-official-docker-ab-c50-round2'   = "Get-Content $Run\run-02-DockerDesktop-trial02-web-c50.txt"
    '07b-official-status-failed-starts'   = "Get-Content $Run\COMPLETE.txt; Import-Csv $Run\starts.csv | Format-Table run, environment, attempt, @{n='time';e={`$_.time.Substring(11,8)}}, result, seconds, note -AutoSize; Get-Content $Run\summary.txt -TotalCount 3"
    '07c-official-results-table'          = "Import-Csv windows\metadata\official-validation-20261231-160907\statistics.csv | ForEach-Object { `$r = `$_; [pscustomobject]([ordered]@{ metric = (`$r.metric + ' ' + `$r.concurrency).Trim(); env = `$r.environment } + `$(`$h = [ordered]@{}; 'r1','r2','r3','r4','r5','mean','sample_sd','min','max' | ForEach-Object { `$h[`$_] = '{0:F2}' -f [double]`$r.`$_ }; `$h)) } | Format-Table * -AutoSize"
}
if (-not $Shot) {
    foreach ($name in $Shots.Keys) {
        Start-Process conhost.exe -ArgumentList "pwsh.exe -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Shot $name" -Wait
    }
    return
}

Add-Type -ReferencedAssemblies System.Drawing.Common, System.Drawing.Primitives, System.Runtime, System.Private.Windows.GdiPlus, System.Private.Windows.Core -IgnoreWarnings -WarningAction SilentlyContinue -TypeDefinition @'
using System; using System.Drawing; using System.Runtime.InteropServices;
public static class Win {
  struct R { public int L, T, Rt, B; }
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out R r);
  [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
  [DllImport("user32.dll")] static extern IntPtr SetProcessDpiAwarenessContext(IntPtr c);
  [DllImport("kernel32.dll")] static extern IntPtr GetConsoleWindow();
  public static string SnapSelf(string f) { SetProcessDpiAwarenessContext((IntPtr)(-4)); R r; var h = GetConsoleWindow(); GetWindowRect(h, out r); using (var b = new Bitmap(r.Rt - r.L, r.B - r.T)) { bool ok; using (var g = Graphics.FromImage(b)) { var dc = g.GetHdc(); ok = PrintWindow(h, dc, 2); g.ReleaseHdc(dc); } b.Save(f); return ok + " " + b.Width + "x" + b.Height; } }
}
'@
Set-Location $Root
$Host.UI.RawUI.WindowTitle = "Official run windows-20261231-160907: $Shot"
[Console]::SetWindowSize([Math]::Min(150, [Console]::LargestWindowWidth), [Math]::Min(58, [Console]::LargestWindowHeight))
[Console]::BufferWidth = [Console]::WindowWidth
Clear-Host
Write-Host "> $($Shots[$Shot])" -ForegroundColor Yellow
Invoke-Expression $Shots[$Shot] | Out-Host
Start-Sleep 2
[Win]::SnapSelf("$Root\screenshots\windows\$Shot.png") | Out-Null
