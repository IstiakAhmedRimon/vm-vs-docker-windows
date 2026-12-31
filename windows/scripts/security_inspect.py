"""Read-only security inspection after the official run (handover section 14).

    python windows/scripts/security_inspect.py <output folder>

Starts one environment at a time, only to read its configuration. Changes no setting and attacks nothing.
VM rule given by the user for this inspection: at most 5 starts, all logged as diagnostic. A start without the
correct page in 180 s is a hang: one clean shutdown attempt of 60 s, then benchmark-vbox only is forced off.
"""
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import run_benchmarks as rb
from clock_check import SSH
from stall_trial import BASE, VBOX, VM, redact, settings

OUT = Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True)
REPORT, STARTS = OUT / "security-config.txt", OUT / "starts-diagnostic.txt"
C = rb.CONTAINER
PS = ["powershell", "-NoProfile", "-Command"]
IN_GUEST = [
    "uname -r", "cat /etc/os-release", "lscpu", "id", "ls -l /proc/self/ns",
    "grep -E '^(Cap|Seccomp|NoNewPrivs)' /proc/1/status", "cat /proc/1/attr/current",
    "cat /sys/module/apparmor/parameters/enabled", "cat /sys/kernel/security/lsm", "cat /proc/1/comm",
    "for p in /proc/[0-9]*; do echo \"$(stat -c %U $p) $(cat $p/comm)\"; done | grep -E 'nginx|sshd|systemd$' | sort | uniq -c",
]
VM_ONLY = [
    "systemd-detect-virt", "systemctl is-active ssh nginx apparmor ufw", "ss -tln",
    "grep -rhiE '^ *(PasswordAuthentication|PermitRootLogin)' /etc/ssh/sshd_config /etc/ssh/sshd_config.d",
    "lsmod | grep -i vbox", "sudo -n true",
]


def write(path, text):
    print(text, flush=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(redact(text).replace("\r", "") + "\n")


def show(args, label=None):
    """Run one command and save what it printed. An error is saved as it is, not turned into 'no'."""
    try:
        p = subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=60, env=dict(rb.os.environ, WSL_UTF8="1"))
        text, code = (p.stdout + p.stderr).strip(), p.returncode
    except (OSError, subprocess.TimeoutExpired) as e:
        text, code = f"UNAVAILABLE: {type(e).__name__}", "none"
    write(REPORT, f"\n$ {label or subprocess.list2cmdline([str(a) for a in args])}\n{text or '(no output)'}\n[exit {code}]")


def title(text):
    write(REPORT, f"\n{'=' * 90}\n{text}\n{'=' * 90}")


def log_start(text):
    write(STARTS, f"{datetime.now().astimezone().isoformat(timespec='seconds')} {text}")


def wait_page(kind, t0):
    while time.perf_counter() - t0 < rb.START_TIMEOUT:
        if rb.page_ok(kind, 1):
            return time.perf_counter() - t0
        time.sleep(0.2)
    return None


def start_vm():
    for n in range(1, 6):
        t0 = time.perf_counter()
        rb.vbox("startvm", VM, "--type", "headless", timeout=90)
        seconds = wait_page("VirtualBox", t0)
        if seconds:
            log_start(f"DIAGNOSTIC VM start {n} of at most 5: correct page after {seconds:.1f} s")
            return True
        log_start(f"DIAGNOSTIC VM start {n} of at most 5: HANG, no correct page in 180 s")
        subprocess.run([str(VBOX), "controlvm", VM, "screenshotpng", str(OUT / f"start-{n}-hang.png")], capture_output=True, timeout=30)
        if rb.clean_stop("VirtualBox", 60):
            log_start("clean shutdown worked, no forced power-off")
        else:
            log_start("clean shutdown failed after 60 s; forced power-off of benchmark-vbox only (approved in advance by the user)")
            with open(rb.ROOT / "windows/metadata/forced-poweroffs.txt", "a", encoding="utf-8", newline="\n") as f:
                f.write(f"{datetime.now().astimezone().isoformat()} benchmark-vbox: boot hang in the security inspection, diagnostic start {n}; "
                        "60 s clean shutdown failed; forced off, approved in advance by the user\n")
            subprocess.run([str(VBOX), "controlvm", VM, "poweroff"], capture_output=True, timeout=60)
            time.sleep(5)
            if rb.is_running("VirtualBox"):
                raise SystemExit("VM still running after the forced power-off")
        time.sleep(20)
    return False


if rb.is_running("VirtualBox") or rb.is_running("DockerDesktop"):
    raise SystemExit("both environments must be off first")
write(REPORT, f"Security configuration, read-only inspection, {datetime.now().astimezone().isoformat(timespec='seconds')}\n"
      "Done after the official run windows-20261231-160907. Username and computer name are redacted.\n"
      "Namespace numbers belong to one kernel only and must not be compared between the VM and the container.\n"
      "A command that failed is shown with its error; that means unavailable, not 'off'.")

title("1. WINDOWS HOST")
show(PS + ["$o = Get-CimInstance Win32_OperatingSystem; $r = Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion'; "
           "\"$($o.Caption) build $($r.CurrentBuild).$($r.UBR)\""])
show(PS + ["Get-CimInstance -Namespace root\\Microsoft\\Windows\\DeviceGuard Win32_DeviceGuard | Select-Object "
           "VirtualizationBasedSecurityStatus,SecurityServicesConfigured,SecurityServicesRunning | Format-List"])
show(PS + ["Get-CimInstance Win32_OptionalFeature | Where-Object Name -match '^(VirtualMachinePlatform|HypervisorPlatform|"
           "Microsoft-Hyper-V-All|Microsoft-Windows-Subsystem-Linux)$' | Select-Object Name,InstallState | Format-Table -AutoSize"],
     "Windows features (InstallState 1 = enabled, 2 = disabled)")
show(PS + ["Get-NetFirewallProfile | Select-Object Name,Enabled | Format-Table -AutoSize"])
show(["wsl", "--version"])
show(["wsl", "--list", "--verbose"])
show(["wsl", "-d", "docker-desktop", "uname", "-r"])

title("2. DOCKER ENGINE AND CONTAINER (benchmark-container-win)")
show(["docker", "version", "--format", "{{.Server.Platform.Name}}, Engine {{.Server.Version}}, kernel {{.Server.KernelVersion}}"])
show(["docker", "info", "--format", "SecurityOptions={{json .SecurityOptions}} CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}} Runtime={{.DefaultRuntime}}"])
show(["docker", "inspect", "--format", "Privileged={{.HostConfig.Privileged}} AppArmor={{.AppArmorProfile}} SecurityOpt={{json .HostConfig.SecurityOpt}} "
      "CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} CgroupNamespace={{.HostConfig.CgroupnsMode}} PidMode={{json .HostConfig.PidMode}} "
      "IpcMode={{.HostConfig.IpcMode}} UsernsMode={{json .HostConfig.UsernsMode}} NetworkMode={{.HostConfig.NetworkMode}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} "
      "User={{json .Config.User}} Mounts={{json .Mounts}} Ports={{json .HostConfig.PortBindings}} NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}} "
      "MemorySwap={{.HostConfig.MemorySwap}} PidsLimit={{json .HostConfig.PidsLimit}}", C])
t = time.perf_counter()
rb.run(["docker", "start", C])
s = wait_page("DockerDesktop", t)
log_start(f"DIAGNOSTIC container start: {f'correct page after {s:.1f} s' if s else 'NO correct page in 180 s'}")
try:
    for command in IN_GUEST:
        show(["docker", "exec", C, "sh", "-c", command], f"docker exec {C} sh -c \"{command}\"")
finally:
    log_start(f"container stopped cleanly: {rb.clean_stop('DockerDesktop', 30)}")

title("3. VIRTUALBOX VM (benchmark-vbox)")
show([VBOX, "--version"])
show([VBOX, "showvminfo", VM, "--machinereadable"])
if start_vm():
    try:
        show(PS + ["Select-String -Path \"$env:USERPROFILE\\VirtualBox VMs\\benchmark-vbox\\Logs\\VBox.log\" -Pattern 'fall back to NEM|APIC emulation mode|VT-x' | "
                   "ForEach-Object Line"], "VBox.log lines about the execution backend")
        for command in IN_GUEST + VM_ONLY:
            show([*SSH, command], f"ssh benchmark-vbox \"{command}\"")
    finally:
        stopped = rb.clean_stop("VirtualBox", 60)
        log_start(f"VM stopped cleanly after the inspection: {stopped}")
else:
    write(REPORT, "\nVM guest part UNAVAILABLE: 5 of 5 starts hung")
same = sorted(settings()) == sorted(BASE.read_text(encoding="utf-8").splitlines())
write(REPORT, f"\nVM settings equal the saved baseline after the inspection: {same}")
log_start(f"END. VM running: {rb.is_running('VirtualBox')}, container running: {rb.is_running('DockerDesktop')}")
