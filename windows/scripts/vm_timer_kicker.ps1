# Timer workaround for benchmark-vbox (https://github.com/VirtualBox/virtualbox/issues/1003).
#
# VirtualBox runs all guest timers on the last vCPU. On the Windows hypervisor that vCPU can
# stay in guest code and never return, so the timers stop. Asking VirtualBox for one register
# of that vCPU makes it return for a moment and run the timers.
#
# It only READS a register, through VirtualBox's own COM interface. It changes no setting.
# Start it before the VM. It waits for the VM, follows restarts, and ends when StopFile appears.
param(
    [string]$StatusFile = "$env:TEMP\vm_timer_kicker.json",
    [string]$StopFile = "$env:TEMP\vm_timer_kicker.stop",
    [int]$IntervalMs = 2,
    [int]$MaxMinutes = 60
)
$ErrorActionPreference = 'Stop'
$vmName = 'benchmark-vbox'
$running = 6   # MachineState_Running in VirtualBox 7.2
$shared = 1    # LockType_Shared

# Without this, a 2 ms sleep on Windows can take about 15 ms. It ends with this process.
Add-Type -Namespace Win -Name Mm -MemberDefinition '[DllImport("winmm.dll")] public static extern uint timeBeginPeriod(uint ms);'
[void][Win.Mm]::timeBeginPeriod(1)

$me = [Diagnostics.Process]::GetCurrentProcess()
$clock = [Diagnostics.Stopwatch]::StartNew()
$cpuAtStart = $me.TotalProcessorTime.TotalSeconds   # leave out PowerShell's own startup
$machine = (New-Object -ComObject VirtualBox.VirtualBox).FindMachine($vmName)
$cpu = $machine.CPUCount - 1
$stat = [ordered]@{ pid = $PID; vcpu = $cpu; attached = $false; attach_count = 0; kicks = 0
    attached_s = 0.0; kicks_per_s = 0.0; max_call_ms = 0.0; max_gap_ms = 0.0; cpu_s = 0.0; cpu_cores = 0.0; last_error = '' }
$attachedMs = 0.0

function Save-Status {
    $me.Refresh()
    $stat.cpu_s = [math]::Round($me.TotalProcessorTime.TotalSeconds - $cpuAtStart, 3)
    $stat.cpu_cores = [math]::Round($stat.cpu_s / $clock.Elapsed.TotalSeconds, 4)
    $stat.attached_s = [math]::Round($script:attachedMs / 1000, 1)
    if ($script:attachedMs -gt 0) { $stat.kicks_per_s = [math]::Round(1000 * $stat.kicks / $script:attachedMs, 1) }
    [IO.File]::WriteAllText("$StatusFile.tmp", ($stat | ConvertTo-Json -Compress))
    [IO.File]::Move("$StatusFile.tmp", $StatusFile, $true)
}
function Test-Stop { [IO.File]::Exists($StopFile) -or $clock.Elapsed.TotalMinutes -ge $MaxMinutes }

Save-Status
while (-not (Test-Stop)) {
    if ($machine.State -ne $running) { [Threading.Thread]::Sleep(50); continue }
    $session = New-Object -ComObject VirtualBox.Session
    try {
        $machine.LockMachine($session, $shared)
        $debugger = $session.Console.Debugger
        $stat.attached = $true; $stat.attach_count++
        $last = $clock.Elapsed.TotalMilliseconds; $saved = $last
        while ($true) {
            $t0 = $clock.Elapsed.TotalMilliseconds
            [void]$debugger.GetRegister($cpu, 'rip')
            $t1 = $clock.Elapsed.TotalMilliseconds
            $stat.kicks++
            $stat.max_call_ms = [math]::Max($stat.max_call_ms, [math]::Round($t1 - $t0, 2))
            $stat.max_gap_ms = [math]::Max($stat.max_gap_ms, [math]::Round($t1 - $last, 2))
            $attachedMs += $t1 - $last
            $last = $t1
            if ($t1 - $saved -gt 1000) {
                $saved = $t1
                Save-Status
                if (Test-Stop) { break }
            }
            [Threading.Thread]::Sleep($IntervalMs)
        }
    }
    catch { $stat.last_error = "$($_.Exception.Message)" }   # normal when the VM shuts down
    finally {
        $stat.attached = $false
        $debugger = $null
        try { $session.UnlockMachine() } catch { }
        Save-Status
    }
    [Threading.Thread]::Sleep(50)
}
Save-Status
