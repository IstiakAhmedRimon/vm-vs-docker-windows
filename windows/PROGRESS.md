# Windows study progress

## Phase 0: read-only inventory (31 December 2026)

Status: **inventory done, gate passes with warnings, approved by the user.**
Nothing was installed, deleted or reconfigured. Raw output: `windows/metadata/` (username and hostname redacted).

### Host

| Item | Value |
|---|---|
| Machine | Desktop, Gigabyte Z490M, no battery |
| CPU | Intel Core i7-10700, 8 cores / 16 threads |
| RAM | 16 GB (15.9 GiB visible), 5.8 GiB free at capture |
| SSD | 256 GB NVMe, holds C: (40.7 GiB free) |
| HDD | 1 TB SATA, holds D: E: F: G: (219-227 GiB free each) |
| OS | Windows 11 Pro, build 26300 |
| Power plan | Balanced |
| VBS | Running (service 2, Memory Integrity); leave on |
| WSL | 3.0.5.0, kernel 6.18.58.1-1, no `.wslconfig`; `Ubuntu` and `docker-desktop`, both version 2 |
| Docker | Desktop 4.102.0, Engine 29.10.1, Linux containers, WSL 2 kernel, sees 16 CPUs / 7.711 GiB |
| Other tools | Python 3.15.2, Git 2.56.1, OpenSSH 9.5p2, curl 8.23.0 |

### Gate (handover section 7)

| Check | Result |
|---|---|
| Hardware virtualization | PASS: hypervisor present and WSL 2 distros running |
| Disk, 40+ GiB recommended | PASS, marginal on C: (40.7 GiB); ample on the HDD |
| RAM | PASS with warning: 5.8 GiB free, close other apps before measuring |
| Ports 8080, 8081, 2222 | PASS: no listeners, not in excluded ranges |
| WSL 2 capable | PASS |

`VirtualizationFirmwareEnabled` and `SecondLevelAddressTranslationExtensions` read `False`. Windows commonly reports this while a hypervisor is already running; it does not mean virtualization is off here.

### Missing

- VirtualBox: not at the default path and no uninstall entry found.
- ApacheBench `ab.exe`: not on PATH or in the common folders checked.
- At the time of Phase 0 this folder was empty and not a Git repository. Fixed on 31 December, see Phase 2. `origin` is still not set.
- Correction: `CLAUDE.md` was first reported as not found. It was in Downloads; the first search did not look for that name.
- Linux raw results: the zip has no CSVs or raw logs.

### Found outside this folder (copied in later, see Phase 2)

- `Downloads/PROJECT_HANDOVER.md`: the copy read for this phase.
- `Downloads/vm-vs-docker-main.zip`: `web/index.html` and `web/nginx.conf` match the SHA-256 values in the handover.

### Decisions needed

1. URL of the user's own repository (still open).
2. Docker image: decided, matched Ubuntu (see Phase 2).
3. VM disk location: decided, SSD (C:). Stop if C: free space goes below 25 GiB.
4. WSL global CPU/memory budget, and the memory/disk measurement methods.

### Do not touch

Docker already holds 18 images, 186 volumes (18.24 GB) and 21.2 GB of build cache from other work. Never prune volumes.

## Order change (31 December 2026)

The user chose to finish the Docker part before the VM. VirtualBox and `ab.exe` are not installed, and no install was started. Phase 1 is therefore only partly done: Docker, WSL, Python and Git are verified; VirtualBox and `ab.exe` are deferred.

## Phase 2: Docker setup (31 December 2026)

Status: **Docker gate passed and approved by the user.** No official measurement has been made.

### Project files

- Repo zip contents, `docs/PROJECT_HANDOVER.md` and `CLAUDE.md` copied from Downloads. Nothing was overwritten.
- `web/index.html` and `web/nginx.conf` match the expected SHA-256 values.
- `git init` on `main`, `core.autocrlf=false` for this repo, `CLAUDE.md` in `.git/info/exclude`. No commit, no remote, no push.

### Image decision (deviation from the proposal)

The image is the Ubuntu 24.04 recipe in `docker/Dockerfile`, to match the Linux study. The original proposal said `nginx:alpine`. The teacher should be told. Never mix results from the two images.

### Verified

| Check | Result |
|---|---|
| Engine | Linux containers, kernel 6.18.58.1-microsoft-standard-WSL2, 16 CPUs, 7.711 GiB RAM |
| Docker data | C: (SSD), `docker_data.vhdx` 49.36 GiB; C: has 40.7 GiB free |
| Before setup | No containers, so no auto-restart policies; port 8080 and the container name were free |
| Image | `vm-docker-benchmark:windows-1.0`, `sha256:9190892d7918...`, 146,733,105 bytes reported |
| Page on 8080 | HTTP 200, 3480 bytes, hash matches `web/index.html` |
| `nginx.conf` in container | Hash matches, `nginx -t` passes |
| Limits | 2 CPUs, 2 GiB memory, no additional swap, restart `no`, no mounts; also confirmed in cgroup files |
| Packages | Nginx 1.24.0-2ubuntu7.23, Sysbench 1.0.20+ds-6build2: same versions as recorded for Linux |
| Sysbench | Works. 3-second smoke test only, **not a result** |
| Stop and start | Clean stop (exit 0, no OOM), page hash matches after restart |
| Existing objects | All 18 earlier images and 186 volumes still present; no prune used |

Evidence in `windows/metadata/`: `docker-precheck.txt`, `docker-build.txt`, `docker-verify.txt`, `docker-smoke-sysbench.txt`, `docker-stop-start.txt`, `docker-inspect-container.json`, `docker-inspect-image.json`, `docker-untouched-check.txt`.

`benchmark-container-win` was stopped cleanly (exit 0) before the VM work and kept. Docker Desktop stays running.

### First commit

Commit `a5410ea` on `main`, then branch `windows-experiment`. Not pushed; no remote is set. The scan found no keys, passwords, disk images or Windows username. The files do contain both students' names and IDs (part of the original page) and the teammate's Linux path; the user approved committing them unchanged.

## Phase 1 (continued) and Phase 3: VirtualBox and VM (31 December 2026)

Status: **VM created; Ubuntu installed later the same day by autoinstall (next section).**

| Item | Value |
|---|---|
| VirtualBox | 7.2.24r175303 from download.virtualbox.org; SHA-256 matches the published value; valid Oracle signature; silent install, exit 0 |
| After install | Docker page HTTP 200 with matching hash, container stopped again; both WSL distros running; hypervisor, VBS and Memory Integrity still on |
| ISO | `D:\iso\ubuntu-24.04.5-live-server-amd64.iso`, SHA-256 matches the published value |
| VM | `benchmark-vbox`, 2 vCPU, 2048 MiB RAM, BIOS, 12 GiB dynamic VDI on C: (SSD) |
| Network | NAT; 127.0.0.1:8081 to 80, 127.0.0.1:2222 to 22 |
| Extras | No shared folders, clipboard and drag-and-drop disabled, audio off |
| C: free | 40.25 GiB after creating the VM |

`ab.exe` is still not installed. Execution backend: `VBox.log` shows VT-x is not available to VirtualBox and it falls back to NEM (Windows Hypervisor Platform), as expected beside WSL 2.

Evidence in `windows/metadata/`: `docker-stopped-before-vm.txt`, `virtualbox-installer.txt`, `virtualbox-version.txt`, `ubuntu-iso.txt`, `docker-after-virtualbox.txt`, `vbox-showvminfo-before-install.txt`.

### Ubuntu installation by autoinstall (31 December 2026)

Status: **Ubuntu installed, SSH works, approved by the user.** Nginx, Sysbench and the web page are not on the VM yet.

Deviation: the handover describes a manual install. The user chose Ubuntu's official autoinstall instead.

1. The VM was in a saved state at the installer's language screen with a 2 MiB VDI, so nothing was installed. It was resumed to confirm this, then powered off with the user's approval.
2. A dedicated ED25519 key was created (`vm_benchmark_win`, no passphrase, for automated tests). Only the public key went to the VM.
3. The user typed the VM password in their own window; only its SHA-512 crypt hash was saved.
4. A small `CIDATA` seed ISO (`user-data`, `meta-data`) was built with Windows' built-in IMAPI2 and attached as a second DVD. No extra tool was installed.
5. The installer's "Continue with autoinstall?" prompt was answered `yes` with VBoxManage keyboard input, as the user asked. Enter was also sent once at the GRUB menu.
6. The install ran from 10:47:54 to about 11:03 and ended with a power-off. The Ubuntu ISO and seed were then detached and the VM booted from its own disk.

| Check | Result |
|---|---|
| System | Ubuntu 24.04.5 LTS, kernel 6.8.0-163-generic, standard server, not minimized |
| Resources | 2 vCPU, 2048 MiB configured (1967 MiB visible) |
| Disk | 12 GiB, ext4 root, no LVM; VDI file 4208 MiB |
| SSH | Key login as `ubuntu` on 127.0.0.1:2222 works; password login over SSH disabled in the autoinstall file |
| Sudo | Needs a password (`sudo -n` fails) |
| Snaps | None installed |
| C: free | 36.07 GiB |

The seed files and password hash were in `D:\vm-seed`, outside the repo. Deleted with the user's approval on 31 December. The Ubuntu ISO and SSH key are kept.

Points to settle before measuring:

- **Swap:** the installer created a 2 GiB swap file. Now turned off, see the next section.
- **Clock and CPU stalls:** during the install `VBox.log` recorded 12 abandoned clock catch-ups, about 1,051 s in total, and the guest reported CPU soft lockups of 23 to 57 s. Followed up in the next section.
- **Kernel:** the Linux study's VM used 6.8.0-155-generic; this one has 6.8.0-163-generic.

Evidence in `windows/metadata/`: `vm-guest-check.txt`, `vbox-showvminfo-after-install.txt`, `VBox-install.log`.

### Stall and clock check (31 December 2026)

Status: **NOT CLEAN.** The user chose to try VM-only settings; see the next section. All numbers here are diagnostics, not results.

Swap was turned off permanently in the VM (user ran `windows/scripts/vm-step-a.sh` with sudo): the `/etc/fstab` line is commented out, a backup is in `/etc/fstab.before-swap-off`, and `/swap.img` is left on disk unused. The same script installed Sysbench 1.0.20+ds-6build2, the same version as the container.

| Check (VM clock against Windows clock) | Windows | VM | Drift |
|---|---|---|---|
| Idle, 5 minutes | 300.0037 s | 300.0036 s | -0.0001% |
| Sysbench diagnostic 1 | 10.0213 s | 10.0212 s | -0.0003% |
| Sysbench diagnostic 2 | 10.0221 s | 10.0222 s | +0.0006% |
| Sysbench diagnostic 3 | 10.0192 s | 10.0193 s | +0.0006% |

- Clock: good. Worst drift in any interval or clock was 0.0269%, limit 1%. Clock source `tsc`.
- No soft lockups in the VM and no new timer messages in `VBox.log` since the install finished.
- Windows during the sysbench runs: CPU 14-17%, at least 4141 MiB RAM free. During idle: CPU median 12%, at least 2486 MiB free.
- **Problem:** in each sysbench run, a small watcher that should wake every 0.05 s did not run for 8.9 to 9.7 s.

A second test (`stall-diagnosis.txt`) separated the cause:

| Load | Longest gap in the VM | Timer interrupts on the busiest vCPU |
|---|---|---|
| Idle, 5 s | 0.055 s | 6344 |
| Sysbench, 1 thread, 5 s | 4.999 s | 1081 |
| Sysbench, 2 threads, 10 s | 9.022 s | 1269 |
| Plain busy loop, 2 vCPUs, 5 s | 4.008 s | 1218 |

The same busy-loop test in WSL Ubuntu on the same PC had a longest gap of 0.054 s, so neither the test nor the PC in general is the cause.

Reading: while a VM program keeps the CPU busy, timer interrupts mostly do not reach the VM, so other work in the VM waits. The stalls therefore still happen under CPU load, not only during the installation. Likely cause, not proven: VirtualBox runs on the Windows hypervisor (NEM) here and `VBox.log` says `APIC emulation mode: VirtualBox`, so VirtualBox itself has to deliver the timer interrupts. A web search found no matching known issue.

Effect: the sysbench figure uses a correct clock, but one program can block the others in the VM. Web tests, SSH and shutdown could be affected; this has not been measured.

### Other differences to report

- **Kernel:** 6.8.0-155-generic in the Linux study's VM, 6.8.0-163-generic here.
- **Network adapter:** VirtIO in the Linux study's VM, emulated Intel PRO/1000 (82540EM, `e1000`) here.
- **Updates:** 45 packages are upgradable and were left alone; none come from the security pocket. Automatic updates are on (package lists and unattended upgrades). The user decided to turn them off until the benchmark is finished and then turn them on again (`windows/scripts/vm-updates.sh off|on`, run by the user with sudo).

### VM setting trials for the stalls (31 December 2026, 11:22 to 12:05)

Status: **no setting passed. Baseline restored and verified identical.** All numbers are diagnostics, not results.

Method: one setting at a time on `benchmark-vbox`, always from the saved baseline, same test each time (`windows/scripts/stall_trial.py`). PASS needed, in three 2-thread sysbench runs, a longest pause under 0.5 s, drift under 1% and no new lockups.

| Setting | Boots tried | Boot hangs | Longest pause under load | Worst drift | Result |
|---|---|---|---|---|---|
| Baseline (`default` = kvm, x2apic on) | 5 | 3 | 9.7 s (measured before the trials) | 0.0023% | FAIL |
| paravirt `hyperv` | 2 | 2 | not reached | not reached | FAIL |
| paravirt `none` | 2 | 2 | not reached | not reached | FAIL |
| paravirt `minimal` | 2 | 1 | 10.036 s | 11.78% | FAIL |
| paravirt `legacy` (same as `none` on this VM) | 1 | 1 | not reached | not reached | FAIL |
| x2apic off, plain APIC on | 1 | 0 | 9.987 s | 0.1318% | FAIL |

Notes:

- **New finding: the VM often hangs while booting**, at `Loading essential drivers`, also with the baseline. A good boot gave SSH in 20 to 55 s. A hung one was stuck for about 210 s in one case and still stuck after more than 5 minutes in others. This would spoil the startup-time metric.
- "Not reached" means the VM never got far enough to run the load test. Those settings failed the rule, but their pause under load is unknown.
- Baseline boots counted: `baseline`, `baseline-2`, `baseline-3`, and two boots after restoring it.
- Two entries in `summary.jsonl` are not real tests: `paravirt-none` (the previous hang could not be shut down) and `x2apic-off` (VirtualBox also turned the plain APIC off and refused to start). Both were repeated under a new name.
- In the first hang the VM continued after Shift key events were sent, but that did not work the second time, so it proves nothing.
- `minimal` reports one kernel line (`clock-skew test skipped`); it is a clock notice, not a lockup.
- Forced power-off was used only for boot hangs, after a clean shutdown was tried and with the user's approval; each one is listed in `forced-poweroffs.txt`.

Next: turn automatic updates off, install Nginx (`windows/scripts/vm-step-b.sh`), and check whether web serving is stable before deciding on another VirtualBox version.

Evidence: `windows/metadata/stall-trials/`, including every failed output and screenshot.

### Nginx on the VM (31 December 2026)

The user ran both sudo steps. Automatic updates are off (turn on again after the benchmark with `vm-updates.sh on`). Port 8081 gives HTTP 200, 3480 bytes; the page and `nginx.conf` hashes match the source; Nginx 1.24.0-2ubuntu7.23 and Sysbench 1.0.20+ds-6build2 match the container. One short diagnostic web check without the kicker: 1000 requests at concurrency 10, 0 failed.

### Timer workaround ("kicker") test (31 December 2026, from 12:11)

Status: **FAIL. The workaround helps but is not reliable enough.** Diagnostics only, not results.

The stalls match VirtualBox issue 1003 (https://github.com/VirtualBox/virtualbox/issues/1003, open): VirtualBox runs all timers on the last vCPU, and on the Windows hypervisor that vCPU can stay in guest code so the timers stop. Others report it on 7.2.24, including the boot hang (the kernel's raid6 benchmark waits for a timer tick).

`windows/scripts/vm_timer_kicker.ps1` is our own script. It reads one register of the last vCPU about every 2 ms through VirtualBox's COM interface and changes no setting. The VM kept its baseline settings.

| Check | Rule | Result |
|---|---|---|
| Clean boots | 10 of 10 | 3 clean, then boot 4 froze: FAIL |
| Page after start | correct page | boots 1 to 4: 21.58, 21.40, 20.66, 20.92 s |
| Three sysbench runs | pause < 0.5 s, drift < 1% | not run, stopped after the failure |
| Web at 10, 50, 100 | 0 failures | not run |
| Lockups | none | none in boots 1 to 3; boot 4 could not be read |
| Kicker's own CPU | record only | 0.038 cores on average, 332 reads per second, longest gap 34 ms |

- **It did help:** a VM hung at boot without the kicker served the page 5.4 s after the kicker was attached.
- **Boot 4:** the page was served once, then the VM stopped answering web and SSH and ignored clean shutdown, while the kicker was attached and reading. One core stayed busy. vCPU 0 stayed at one address with interrupts disabled, and pause/resume did not help. This does not look like the timer problem; the cause is unknown, and the kicker itself is not ruled out.
- **Invalid first run:** the first version waited for state number 5, but "running" is 6 in VirtualBox 7.2, so it never attached. Those two boots (one good, one hung) say nothing about the kicker. Kept in `invalid-kicker-never-attached/`.
- No forced power-off was used in this test. The VM stayed frozen from boot 4 until the user approved one forced power-off at 12:28 (`windows/metadata/forced-poweroffs.txt`).

VirtualBox 7.1.18, the latest 7.1 release, has the same timer code as 7.2.24 (`TM.cpp`, `TMAll.cpp` and the NEM run loop were compared), so it is unlikely to fix the stalls. A test plan was given to the user. Nothing was reinstalled.

Evidence: `windows/metadata/vm-web-verify.txt` and `windows/metadata/kicker-test/`.

### Final platform decision (31 December 2026)

The user keeps the original plan: VirtualBox 7.2.24, WSL 2 and Docker Desktop, baseline VM settings. No Hyper-V VM, no VirtualBox 7.1, no kicker. The instability is written up in `windows/VIRTUALBOX_FINDING.md`.

## Phase 4: web client (31 December 2026)

ApacheBench 2.3 from Apache Lounge (httpd 2.4.72, Win64), which Apache's Windows page links to. The SHA-256 matches the published value; `ab.exe` itself is not signed. Only `ab.exe`, its libraries and the licence files were extracted to `D:\tools\apache-ab`. No Apache service. Details: `windows/metadata/apachebench.txt`.

Smoke test, 1000 requests at concurrency 10 on each environment: 1000 complete, 0 failed, 0 non-2xx, length 3480. Gate met.

## Phase 5: benchmark script (31 December 2026)

### Rules fixed before any official data (deviation from the original protocol)

The original protocol did not expect failed boots. Because the VM can hang, the user fixed these rules first:

- Five valid rounds: VM-Docker, Docker-VM, VM-Docker, Docker-VM, VM-Docker. Every start attempt is logged as success or failure.
- No correct page within 180 s is a failed start: clean shutdown for 30 s, then only that VM or container is forced off, wait 20 s, retry in the same round. Same rule for Docker.
- At most 25 VM starts in total. If reached, the run stops and the partial data is marked incomplete.
- A VM that freezes after a good start makes that trial invalid, with the reason, and the whole trial is repeated. Invalid data is kept in `invalid_results.csv`.
- Startup statistics use successful starts only and are always reported with the failure count and rate.
- Clock drift against Windows is recorded for every sysbench run. Above 1% is invalid.
- `ab` timeouts and failed requests are recorded as they are. Slow valid runs are never dropped.

Details the script needed that the rules did not give:

- "Freeze" means no correct page, or no shell answer, for 60 s. A VM with no page that also ignores clean shutdown for 90 s at the end of a trial counts as frozen too.
- Docker also has a limit of 25 starts. One `ab` run is stopped after 300 s.
- Drift uses the guest's uptime clock; the wall-clock drift is saved beside it.
- Startup counts for a trial that later becomes invalid stay in `starts.csv` as a successful start, but its time is not in `raw_results.csv`.

### Parser tests

`windows/scripts/test_parsers.py`: 4 of 4 pass on real output from both environments, including a real refused connection. Failed, non-2xx and wrong-length cases use real output with one line changed.

### Pilot round (12:40 to 12:44, `results/windows/pilot-20261231-124014/`, not in the dataset)

One valid trial each, one start each, no failed start. VS Code, Claude Code and browsers were open.

| Metric | VM | Docker |
|---|---|---|
| Startup | 21.180 s | 0.652 s |
| Windows free-memory change | 683.5 MiB | -52.1 MiB |
| Disk (different methods) | 4446.0 MiB | 140.0 MiB |
| Sysbench | 1214.68 events/s | 1180.28 events/s |
| Clock drift | -0.047% | -0.032% |
| Web at 10 | 3642.63 req/s | 4412.23 req/s |
| Web at 50 | 139.08 req/s | 4112.70 req/s |
| Web at 100 | 151.84 req/s | 4338.53 req/s |

- All six 5000-request runs: 5000 complete, 0 failed.
- **Ports:** at most 78 of the 16384 dynamic ports were in use before or after a run, so there is no sign of exhaustion. Use during a run was not sampled.
- **VM web speed drops about 25 times from concurrency 10 to 50.** The cause was not tested. No request failed, so by the rules this is a slow valid run and stays.
- **The Docker memory value is negative,** so this metric cannot show the container's memory in one round: WSL 2 is already running before the container starts, and Windows' own changes are larger. The team still has to confirm the memory metric.
- **VM timers lagged during the pilot.** `VBox.log` shows a missed heartbeat about 56 s after VM start (around the sysbench run) and gives up on a 60 s timer lag at about 2 min 2 s (during the web tests). `ab` uses the Windows clock, so its speeds are not distorted by the VM clock, but the VM itself was stalling. The 1% drift rule covers sysbench only, so the trial stays valid. In the run at 50, most requests took about 510 ms.

Next: the user confirms the open points, then runs the official five rounds alone (Phase 6). Not started.

### Third vCPU test (31 December 2026, 13:02 to 13:08)

Status: **FAIL. 2 vCPUs restored; settings equal the baseline.** Diagnostics only.

Idea: VirtualBox runs all timers on the last vCPU. With 3 vCPUs and `nr_cpus=2` in Ubuntu, the third stays unused by the guest and free for timers. The 7.2.24 source showed no reason against it, although the code of its wait loop was not found. The powered-off VDI was first copied to `D:\vm-backup\before-3vcpu-20261231` (SHA-256 matches).

| Check | Rule | Result |
|---|---|---|
| Guest CPUs and RAM | 2 online, RAM unchanged | 2 online (0-1); 2014912 to 2014916 KiB, before 2014916 |
| Clean boots | 10 of 10 | 6 clean, boot 7 froze: **FAIL** |
| Page after start | correct page | boots 1 to 6: 22.32, 20.83, 19.52, 21.25, 23.34, 19.21 s |
| Lockups and timer lag lines | none | none in boots 1 to 6 |
| Three sysbench runs, web at 10, 50, 100 | see rule | not run, stopped after the failure |

- **Boot 7** got further than the usual hang: services were starting, then the screen stayed unchanged for about 4 minutes. vCPU 2 was still waiting unused, as intended. vCPU 0 stood at one address with interrupts off.
- **Same freeze as kicker boot 4:** both vCPUs stood at the same kernel code addresses after removing the random offset. So there is a second problem beside the timer one, and the kicker did not cause it.
- Whether the third vCPU fixes the sysbench stalls is unknown, because that part was not reached.
- Two forced power-offs, both boot hangs, are in `windows/metadata/forced-poweroffs.txt`: a 2 vCPU boot started from the VirtualBox window at 12:54, and boot 7.
- After boot 7 the VM started normally, the disk mounted cleanly and both file hashes match.
- `run_benchmarks.py` now also stops if the VM does not have 2 CPUs or still has `nr_cpus` in its boot options.

Evidence: `windows/metadata/third-vcpu-test/`.

### Decisions by the user (31 December 2026)

- **Memory:** keep the Windows free-memory change; report `docker stats` separately.
- **Disk:** VDI file length and Docker image plus writable layer, with separate labels.
- **Docker image:** keep the Ubuntu image.

**Open item: the teacher has not been told that the Ubuntu image replaces `nginx:alpine` from the proposal.**

Next: the user removes `nr_cpus=2`, then one more full pilot round runs with the final settings. The first pilot is kept.

### Final settings and second pilot (31 December 2026, 13:15 to 13:21)

The user removed `nr_cpus=2` and made the baseline final: 2 vCPUs, no `nr_cpus`, no kicker, no more fixes. After a clean shutdown and a new boot: nproc 2, no `nr_cpus`, settings identical to the baseline, page and config hashes correct (`windows/metadata/final-baseline/check.txt`).

Pilot 2 is `results/windows/pilot-20261231-131719/`. Both pilots are kept and neither is in the dataset.

| Metric | VM pilot 1 | VM pilot 2 | Docker pilot 1 | Docker pilot 2 |
|---|---|---|---|---|
| Startup, s | 21.180 | 21.246 | 0.652 | 0.762 |
| Windows free-memory change, MiB | 683.5 | -42.2 | -52.1 | 94.1 |
| `docker stats` memory, MiB | - | - | 5.961 | 6.477 |
| Disk (different methods), MiB | 4446.0 | 4587.0 | 140.0 | 140.0 |
| Sysbench, events/s | 1214.68 | 622.24 | 1180.28 | 1206.67 |
| Clock drift | -0.047% | +0.060% | -0.032% | -0.012% |
| Web at 10, req/s | 3642.63 | 3815.84 | 4412.23 | 4542.85 |
| Web at 50, req/s | 139.08 | 141.16 | 4112.70 | 4026.62 |
| Web at 100, req/s | 151.84 | 154.51 | 4338.53 | 4410.50 |

- Every web run: 5000 complete, 0 failed. No failed start in either pilot. At most 106 of 16384 dynamic ports in use before or after a run.
- **VM sysbench halved in pilot 2** because one thread did all 6224 events and the other none. Clock drift was fine, so the trial is valid by the fixed rules and the rules were not changed.
- **The free-memory metric is noisy with apps open.** Free memory moved by about 470 MiB during the five samples after the VM start in pilot 2. Close other apps for the official run.

### Windows check before the official run (read-only)

No restart pending. One optional Intel PCIe driver is offered and not downloaded. Sleep, hibernate and display timeout on mains power: never. Power plan: Balanced. Free RAM 5.25 GiB with browsers, VS Code, Notion and Slack open; C: 35.6 GiB, D: 210.8 GiB free. VM and container off, Docker Desktop running.

Next: the user runs the official five rounds alone (Phase 6). Not started.

## Phase 6: official run (31 December 2026)

### windows-20261231-134153: not official, protocol deviation

All files are kept, with a `NOT-OFFICIAL.txt` label added. It is not used in the final statistics. The user made this decision and states it was made before seeing the results. For the record: the measured values up to round 2 had appeared in Claude's tool output, but Claude's message to the user gave only the status, no measurements. The next clean run is the official one, whatever its results are.

- **Apps were open:** VS Code, Claude Code, Edge and Chrome.
- **A check ran during it:** in round 2, VM web test at 50, Claude read files, queried VirtualBox and Docker and sent one request to port 8081, because the run was believed to have ended.
- **Windows installed updates during it:** a Defender update just before the start (13:41:16), and update KB5143899 downloading from 13:42:23 and installing from 13:44:37 (Windows event log).
- **It did not finish:** stopped with Ctrl+C (`KeyboardInterrupt`) at 13:51:13, after 9.3 minutes. Four valid trials (rounds 1 and 2), four logged starts, none failed, no invalid trial. The VM start of round 3 was under way and is not in `starts.csv`.

### windows-20261231-135157: stopped by the preflight

Started at 13:51:57 and stopped after 3 seconds because the VM was still running and port 8081 was in use. It measured nothing and is not a run.

### Readiness check at 13:52 (read-only): NOT READY

| Check | Result |
|---|---|
| Docker Desktop | ready, engine 29.10.1, Linux containers |
| Container | off, limits correct, no other container running |
| VM | **still running**, left over from the stopped run |
| VM settings | identical to the baseline |
| Windows restart | **pending** because of the update; no restart since 09:18:49 |
| Ports | 8080 free; **8081 and 2222 in use by the running VM** |
| Free space | C: 30.8 GiB (limit 25), was 35.6 GiB before the update |
| Free RAM | 3.63 GiB with VS Code, Claude Code, browsers, Notion and Slack open |

The update may change the Windows build. The build must be recorded again after the restart, because the pilots ran before the update.

Next: the user shuts the VM down cleanly and restarts Windows, then the readiness check is repeated. The official run has not started.

### Readiness check after the update and restart (14:46 to 15:03)

Status: **`--check` passed on the second VM start. One Windows Update setting should be fixed before the official run.**

| Check | Result |
|---|---|
| Last boot | 31 December 2026, 14:44:01; no restart pending |
| Windows build | **26300.10253**, was 26300.10251 for both pilots and the not-official run |
| Update | KB5143899, reported as installed at 14:45:37 |
| WSL | unchanged: 3.0.5.0, kernel 6.18.58.1-1 |
| VBS and Memory Integrity | unchanged, both running |
| Hyper-V related Windows features | unchanged |
| Hyper-V hypervisor version | `hvix64.exe` is 10.0.26100.10248 now. **The version before the update was not recorded, so it is unknown whether it changed** |
| Docker | unchanged: Desktop 4.102.0, Engine 29.10.1, same image ID. It was not running at first and answered only after 14:49 |
| VirtualBox | unchanged: 7.2.24r175303 |
| VM settings | equal to the baseline |
| C: free | 30.1 GiB (limit 25) |

`--check` (`results/windows/check-20261231-145309/`, 5.1 minutes, not a result):

- **VM start 1 failed:** no correct page in 180 s, the known boot hang. The VM then stopped by itself after the clean shutdown request, so no forced power-off was needed.
- VM start 2: correct page after 21.495 s. Docker start 1: 1.144 s.
- Smoke test on both: 1000 complete, 0 failed, 0 non-2xx, length 3480. Nginx and Sysbench versions match.
- Afterwards the VM and container were off, and ports 8080, 8081 and 2222 were free.

Update pause, two facts that do not agree:

- **Screen:** the user reports that Windows Update shows "Updates paused until ...". The date was not given. The user decided to accept the screen as proof.
- **Registry:** no pause date, and `PausedQualityStatus` and `PausedFeatureStatus` are 0, checked at 14:50, 14:51 and 14:53. There was still no pause date at 15:03.
- **Another setting changed at 14:52:48:** `IsContinuousInnovationOptedIn` became 1. This appears to be the switch "Get the latest updates as soon as they're available", which is not a pause. Claude did not change it back.
- A Defender update was downloaded and installed from 14:54:25 to 14:54:33, during VM start 1. That start had begun at 14:53:22; whether the update played a part in the hang is not known.

Next: the user checks the update setting, closes the open apps and runs the official five rounds alone. The official run has not started.

### windows-20261231-150912: not official, started with apps open, stopped by the user

The user made this decision. All files are kept, with a `NOT-OFFICIAL.txt` label. It has no results: no `starts.csv` and no `raw_results.csv`.

- Started 15:09:12 with VS Code, Claude Code, Edge and Chrome open. Stopped with Ctrl+C at 15:10:27, 71 s into round 1, VM trial 1, so the script's own 180 s limit and recovery were never reached.
- The VM was left running, hung at `Loading essential drivers`. This hang is not in the script's logs.
- **Shutdown signals:** the user's own command never reached VirtualBox, because Git Bash rejected the `&`. Claude then sent the signal from PowerShell three times. VirtualBox accepted each one (exit code 0), but the hung guest did not react, the last time for 120 s. `VBox.log` has no line for these signals.
- **One forced power-off** of `benchmark-vbox` at 15:25:10, approved by the user (`windows/metadata/forced-poweroffs.txt`).

VM check after the forced power-off (one start, 15:27, as the user asked): **not verified.**

- No correct page in 180 s, so the page, the hashes and the disk could not be checked.
- `VBox.log` gives up on a 134 s timer lag at 2 min 57 s, which fits the known timer problem. The VM then shut down cleanly 27 s after the request. No second forced power-off.
- The VM was not started again, because only one start was approved.

At 15:40: VM and container off, ports 8080, 8081 and 2222 free, no benchmark process running. The registry still shows no update pause, and `IsContinuousInnovationOptedIn` is still 1.

Evidence: `windows/metadata/stopped-run-20261231-150912/`.

Next: one more VM start to verify the page, hashes and disk, with the user's approval. The official run has not started.

### VM verification (15:43): PASS

The user approved up to 3 starts; the first one worked. Correct page after 21.1 s.

- Page and `nginx.conf` hashes match, 2 CPUs, no `nr_cpus`, swap 0, automatic updates off (both timers disabled, both apt settings 0).
- Root is ext4, mounted read-write, error and warning counters 0, no ext4 or I/O error in this boot's messages. This is a read-only check, not a full `fsck`.
- Clean shutdown in 5 s. No forced power-off. The backup was not used.
- The check first printed one `FAIL` because of a parsing mistake in the check itself. It was rechecked on the saved output, without a new start, and the correction is in the file.
- Windows Update is now really paused: the registry shows a pause until 7 January 2027 and `IsContinuousInnovationOptedIn` is 0.

Evidence: `windows/metadata/vm-verify-20261231/`.

### Script change before the official run (requested by the user)

Only the preflight and the Ctrl+C handling of `run_benchmarks.py` changed. No measurement, order or rule changed.

- `--run` refuses to start, before it creates a results folder, while `code.exe`, `claude.exe`, `chrome.exe`, `slack.exe` or a Notion process is open. Edge and Firefox only give a warning. This also applies to `--run --pilot`.
- New option `--apps` only lists the open apps (exit code 4 if `--run` would refuse).
- Ctrl+C now shuts the VM and container down cleanly, up to 120 s each. It never forces: a hung VM is reported as still running.
- `START_OFFICIAL_RUN.bat` waits until the apps are closed, waits 5 more minutes, starts `--run` and keeps the window open.
- Tested: the real app check with apps open, the refusal and the Ctrl+C logic with simulated processes, the parser tests (4 of 4), and a copy of the `.bat` with a dummy script. Not tested: a real Ctrl+C on a running VM.

### windows-20261231-154401: not official, disturbed at the start, process stopped by the user's request

The user decided this without seeing any result. All files are kept, with a `NOT-OFFICIAL.txt` label.

- Started by the user at 15:44:00 with VS Code, Claude Code, Edge and Chrome open, before the new app check existed.
- **Disturbed:** at 15:44:16 and 15:44:24, during VM start 1, Claude queried VirtualBox, Docker and the process list without knowing that the run had started. Until 15:48 Claude also edited files, ran tests and made a commit, because the run was believed to have stopped.
- The user's Ctrl+C did not reach the process. At 15:49:30 Claude stopped it at the user's request: PID 7332 (checked to be `run_benchmarks.py --run`) and its child `ab.exe`, nothing else. The run was in round 1, VM trial 1, so the data is partial and `INCOMPLETE.txt` still has its first text.
- VM start 1 failed: no correct page in 180 s, then a clean shutdown. VM start 2: 21.505 s.
- Afterwards the VM shut down cleanly 2 s after the request. No forced power-off, so the page, hash and disk check was not repeated.

Next: the user closes all apps and starts `START_OFFICIAL_RUN.bat`. The official run has not started.

### Screenshots (15:53 to 15:57, not a benchmark)

11 images in `screenshots/windows/`, listed in its README. One container start and one VM start (page after 20.9 s), both stopped cleanly, no hang. Screenshots of official logs and results are missing, because no official run exists yet: there is no `windows-*` folder with a `COMPLETE.txt`.

Next: the official run (`START_OFFICIAL_RUN.bat`), then its validation, then screenshots 06 and 07.

### Automatic start of the official run (31 December 2026, about 16:03)

The user approved starting the official run without anyone at the PC. `windows/scripts/auto_official_run.ps1` was started once by a one-time scheduled task, which is removed right after the start.

- It waits 60 s, closes VS Code, Claude, Chrome, Edge, Slack and Notion (normally, then by force after 30 s), waits 5 minutes and runs `run_benchmarks.py --run` once. Docker Desktop stays open. It never reruns: a marker file blocks a second start.
- No measurement, order or rule changed. The task and the script use normal process priority, because Task Scheduler's default is lower and could affect `ab`.
- The console text goes to `windows/metadata/auto-official-run/`, the picture of the window to `screenshots/windows/`.
- Tested before: a dry run through a scheduled task that was removed while running, and the closing step on two harmless programs.

The outcome is not known at the time of this entry.

### windows-20261231-160907: OFFICIAL, finished

Started automatically at 16:09:07 and finished at 16:57:06 (48.0 minutes, exit code 0). No raw file was changed afterwards: all 167 files had the same SHA-256 before and after the work below.

## Phase 7: validation (31 December 2026)

Status: **PASSED, waiting for the user's approval.** `windows/scripts/validate_run.py` has its own parser and recalculates every value from the raw logs.

| Check | Result |
|---|---|
| Core values | 130 of 130, none missing; all match the raw logs (largest difference 5.0e-07, rounding) |
| Measured `ab` logs | 30 of 30: 5000 complete, 0 failed, 0 non-2xx, length 3480 |
| Warm-up logs | 10 of 10 clean |
| Trials | 10 valid, 0 invalid, order as planned |
| Clock drift during sysbench | worst 0.0685%, limit 1% |
| Starts | VM 12, of which **7 failed (58.3%)**; Docker 5, none failed |

Mean and sample SD, n = 5:

| Metric | VM | Docker |
|---|---|---|
| Startup, s (successful starts only) | 21.044 (0.577) | 0.440 (0.176) |
| Windows free-memory change, MiB | 764.6 (66.6) | 35.6 (39.6) |
| Disk, MiB (different methods) | 4698.0 (25.0) | 140.0 (0.0) |
| Sysbench, events/s | 890.49 (325.71) | 1159.77 (40.42) |
| Web at 10 / 50 / 100, req/s | 3783.85 / 142.21 / 151.91 | 4509.52 / 4537.17 / 4531.74 |
| Mean latency at 10 / 50 / 100, ms | 2.644 / 351.956 / 660.743 | 2.218 / 11.021 / 22.068 |
| p95 latency at 10 / 50 / 100, ms | 4.0 / 516.2 / 1025.8 | 3.8 / 13.2 / 24.0 |

- **13 stalled runs are flagged and kept,** all in the VM: sysbench in rounds 2, 4 and 5 (uneven threads) and all ten web runs at 50 and 100 (p95 of 500 ms or more). The flag limits were chosen after the run and only label data.
- **VM sysbench has two groups:** 1243.50 and 1249.62 events/s without a stall, 623.57 to 682.21 with one. The mean of 890.49 describes neither. Without a stall the VM was slightly faster than the container.
- All 7 failed starts stopped at `Loading essential drivers`. Five ended with a clean shutdown and two were forced off by the fixed rule (`forced-off.csv` in the run folder).
- In VM trials 1 and 5 the guest's wall clock lost about half of the sysbench time against Windows (-51.7% and -49.6%). The uptime clock, which the fixed rule uses, was fine. The cause was not tested.
- One Docker memory value is negative (-20.35 MiB) and the Docker SD is larger than its mean, so this metric cannot show the container's memory reliably.

Windows during the run (`windows-activity.txt`):

- Chrome, Claude, VS Code, Edge, Notion and Slack were open at 16:03 and were closed before the start. **The script only checks these apps.** WhatsApp, Copilot, WPS Office helpers, NeatDM and Phone Link stayed open in the background, so "open apps: none" in the log is not the whole picture.
- No Windows Update event, no Defender update or scan event, no restart. Defender wrote one health report at 16:44:16 and real-time protection was on.
- Small background tasks ran, among them a shadow copy during Docker round 4, a Store update scan at 16:44 and a WPS update task during VM start 10.

Evidence: `windows/metadata/official-validation-20261231-160907/`.

## Phase 8: security inspection (31 December 2026, 17:31)

Status: **done, waiting for the user's approval.** Read-only, after the official run (`windows/scripts/security_inspect.py`). One container start and one VM start (page after 21.0 s), both diagnostic and stopped cleanly. No hang, no forced power-off. VM settings still equal the baseline.

| Item | VM | Container |
|---|---|---|
| Kernel | own kernel, 6.8.0-163-generic | shared WSL 2 kernel, 6.18.58.1 |
| Capabilities of process 1 | all (systemd, inside the VM) | the reduced set `a80425fb`, not privileged |
| Seccomp of process 1 | off | on, Docker's built-in profile |
| AppArmor | on in the VM | off in the WSL 2 kernel |
| User namespace | - | no remapping; the Nginx master runs as root, the workers as `www-data` |
| Reachable from Windows | 127.0.0.1:8081 and 127.0.0.1:2222 | 127.0.0.1:8080 |
| Sharing with Windows | no shared folders, clipboard, drag-and-drop or USB | no mounts |

- Not available: the SSH password setting (the file needs sudo; password login was disabled at installation) and the LSM list in the container.
- This is configuration, not proof that one is safer. No attack was tried.

Evidence: `windows/metadata/security-20261231/security-config.txt`.

### Screenshots, backup and package

- Screenshots 06 and 07 come from the official run only. All images were opened and checked.
- Backup: `D:\results-backup\windows-20261231-160907`, 167 files, all hashes equal to the original.
- `D:\send-to-claude.zip` holds the official folder, `security-config.txt`, this file, `VIRTUALBOX_FINDING.md` and `screenshots/windows/`.
- VM and container are off.

## Results document (31 December 2026)

Status: **done, waiting for the user's review.** Made from the official run `windows-20261231-160907` only.

- `docs/Windows_Results.docx` and `docs/Windows_Results.pdf` (12 pages, the PDF is exported from the DOCX), graphs in `graphs/windows/`.
- Built by `windows/scripts/make_results_doc.py`: results, versions and counts are read from `raw_results.csv` and the logs. The reasons in the table of excluded runs are written text.
- Checked by `windows/scripts/verify_results_doc.py`: the 234 numbers in the two result tables agree with `raw_results.csv`, in the DOCX and in the PDF. Every page was looked at. The DOCX was opened in WPS Office, not in Microsoft Word.
- Nothing was installed. No raw file changed (167 of 167 hashes equal).
- The files are in `docs/` because the user asked for that place.

**Still open:** the teacher has not been told about the Ubuntu image; VM automatic updates are still off (`vm-updates.sh on` when no more VM work is needed); the Linux `raw_results.csv` is needed for Phase 9.

## Changes before the first push (1 January 2027)

Asked for by the user. No raw result, number or screenshot changed and no benchmark was run.

- **Commit messages:** the `Co-Authored-By` lines were removed from all 17 commits on `main` and `windows-experiment`. Files, authors, dates and order are the same. Backup with the old history: `D:\results-backup\vm-vs-docker-before-message-rewrite-20270101.bundle`.
- **Commit ids changed because of this.** `git_commit` in the raw `methodology.json` files and `a5410ea` in this file are old ids. `windows/metadata/commit-map.txt` gives the new ones; the official run used `cc8af6d`, now `1d4af6e`.
- **E-mail address:** the author address in all commits was changed to the GitHub noreply address, which changed the ids once more. Files, names, dates, order and messages are the same. Backup: `D:\results-backup\vm-vs-docker-before-email-rewrite-20270101.bundle`.
- **Results document:** new section 9 "Security configuration", read from `security-config.txt`. Limitations and Screenshots are now sections 10 and 11, and the table of earlier runs is Table 12. 13 pages, every page looked at. All checks of `verify_results_doc.py` pass, now also for the security table.
- **README:** rewritten for the Windows study. The old Linux commands are in `docs/LINUX_COMMANDS.md`.
- `__pycache__/` is in `.gitignore`.
