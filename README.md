# VM vs Docker on Windows 11

A university project for the Cloud Computing course at United International University (UIU). We compare one Linux virtual machine and one Linux container on the same Windows 11 PC:

- **VM:** Ubuntu Server 24.04 in VirtualBox
- **Container:** Ubuntu 24.04 image in Docker Desktop (WSL 2)

Both serve the same web page with the same Nginx and Sysbench versions, 2 CPUs and 2 GiB of memory. We measure startup time, memory, disk use, CPU speed and web speed. This is the Windows part of the project. The Linux part was done by a teammate (see [Credit](#credit)).

**Full results:** [docs/Windows_Results.pdf](docs/Windows_Results.pdf)

## Main results

From the official run `windows-20261231-160907` on 31 December 2026: 5 rounds, mean values.

| Metric | VM | Docker |
|---|---:|---:|
| Startup time, successful starts only | 21.04 s | 0.44 s |
| Failed starts | 7 of 12 | 0 of 5 |
| Windows free-memory change | 764.6 MiB | 35.6 MiB |
| Disk use (different methods) | 4,698 MiB | 140 MiB |
| CPU speed, all rounds | 890 events/s | 1,160 events/s |
| Web speed, 10 clients | 3,784 requests/s | 4,510 requests/s |
| Web speed, 50 clients | 142 requests/s | 4,537 requests/s |
| Web speed, 100 clients | 152 requests/s | 4,532 requests/s |

All 150,000 measured web requests were answered without an error.

### Graphs

The lines show ±1 sample SD and the small dots show the 5 rounds. Some axes are logarithmic: each step is 10 times the step before.

<img src="graphs/windows/01-startup.png" alt="Startup time, successful starts only" width="700">

*Startup time, successful starts only. 7 of 12 VM starts failed and are not in this graph.*

<img src="graphs/windows/02-memory.png" alt="Change in Windows free memory" width="700">

*Change in Windows free memory. The Docker rounds vary by more than their mean.*

<img src="graphs/windows/03-disk.png" alt="Disk use" width="700">

*Disk use. The VM and Docker values use different methods.*

<img src="graphs/windows/04-cpu.png" alt="CPU speed" width="700">

*CPU speed. The VM rounds form two groups: 2 without a stall and 3 with a stall.*

<img src="graphs/windows/05-web-throughput.png" alt="Web speed" width="700">

*Web speed. All VM runs with 50 and 100 clients were stalled.*

<img src="graphs/windows/06-web-mean-latency.png" alt="Mean web latency" width="700">

*Mean web latency. Lower is better.*

<img src="graphs/windows/07-web-p95-latency.png" alt="p95 web latency: 95% of the requests were at least this fast" width="700">

*p95 web latency: 95% of the requests were at least this fast.*

### Limitations

- **VirtualBox had a problem on this PC.** With WSL 2 on, VirtualBox runs on top of the Windows hypervisor. The VM then often stalled or got stuck while starting. The VM numbers include this problem, so they do not show that VMs are always slower.
- **The CPU mean of the VM is misleading.** In the 2 rounds without a stall the VM reached about 1,247 events/s, slightly more than Docker. In the 3 stalled rounds it reached only 624 to 682.
- **All VM web runs with 50 and 100 clients were stalled.** They are slow but valid, so they are kept.
- **Memory is a rough value.** It is the change in free memory of the whole of Windows. One Docker value is even negative. WSL 2 was already running, so its memory is not counted for Docker.
- **Disk use is measured in two ways:** the VDI file for the VM, and the image plus the writable layer for Docker.
- **Small test:** one PC, one VirtualBox version, 5 rounds, no test for statistical significance.
- **The image is Ubuntu, not `nginx:alpine`** as in our first proposal. This matches the VM and the Linux study.
- **Security** was only compared as configuration. It is not proof of which one is safer.

More about the VirtualBox problem: [windows/VIRTUALBOX_FINDING.md](windows/VIRTUALBOX_FINDING.md)

## Screenshots

Real screenshots from 31 December 2026, not edited. Click a title to open or close a group. Times and details are in [screenshots/windows/README.md](screenshots/windows/README.md).

**The same web page from both environments**

| Container, port 8080 | VM, port 8081 |
|---|---|
| <img src="screenshots/windows/04a-web-page-docker-8080.png" alt="Container, port 8080" width="420"> | <img src="screenshots/windows/04b-web-page-vm-8081.png" alt="VM, port 8081" width="420"> |

**The end of the official run**

<img src="screenshots/windows/07a-official-run-window-20261231-160234.png" alt="The window of the run itself: FINISHED, failure rates and summary" width="700">

*The window of the run itself: FINISHED, failure rates and summary.*

<details>
<summary><b>PC and setup (7 pictures)</b></summary>

<img src="screenshots/windows/01-pc-windows-wsl-docker.png" alt="PC, Windows, WSL, Docker and VirtualBox versions" width="700">

*PC, Windows, WSL, Docker and VirtualBox versions.*

<img src="screenshots/windows/02a-docker-containers-list.png" alt="Docker Desktop: the container list" width="500">

*Docker Desktop: the container list.*

<img src="screenshots/windows/02b-docker-container-stats.png" alt="Docker Desktop: the running container and its 2 GB memory limit" width="700">

*Docker Desktop: the running container and its 2 GB memory limit.*

<img src="screenshots/windows/03a-virtualbox-manager.png" alt="VirtualBox: the running VM with 2 processors and 2048 MB" width="500">

*VirtualBox: the running VM with 2 processors and 2048 MB.*

<img src="screenshots/windows/03b-virtualbox-settings-nat.png" alt="VM settings and both port forwards" width="700">

*VM settings and both port forwards.*

<img src="screenshots/windows/05a-docker-hashes-versions.png" alt="Container: file hashes, versions and limits" width="700">

*Container: file hashes, versions and limits.*

<img src="screenshots/windows/05b-vm-hashes-versions.png" alt="VM: the same file hashes and versions, 2 CPUs, swap off" width="700">

*VM: the same file hashes and versions, 2 CPUs, swap off.*

</details>

<details>
<summary><b>Official run: results and logs (7 pictures)</b></summary>

<img src="screenshots/windows/07c-official-results-table.png" alt="All 5 values, mean, sample SD, minimum and maximum" width="700">

*All 5 values, mean, sample SD, minimum and maximum.*

<img src="screenshots/windows/07b-official-status-failed-starts.png" alt="All 17 starts: 7 of 12 VM starts failed, 0 of 5 Docker starts failed" width="700">

*All 17 starts: 7 of 12 VM starts failed, 0 of 5 Docker starts failed.*

<img src="screenshots/windows/06c-official-sysbench-all-rounds.png" alt="CPU results of all rounds" width="700">

*CPU results of all rounds. The VM stalled in rounds 2, 4 and 5.*

<img src="screenshots/windows/06a-official-vm-sysbench-round2.png" alt="VM CPU log, round 2, a stalled run" width="700">

*VM CPU log, round 2, a stalled run.*

<img src="screenshots/windows/06b-official-docker-sysbench-round2.png" alt="Container CPU log, round 2" width="700">

*Container CPU log, round 2.*

<img src="screenshots/windows/06d-official-vm-ab-c50-round2.png" alt="VM web log with 50 clients, round 2" width="700">

*VM web log with 50 clients, round 2. No request failed, but half of them took 509 ms or more.*

<img src="screenshots/windows/06e-official-docker-ab-c50-round2.png" alt="Container web log with 50 clients, round 2" width="700">

*Container web log with 50 clients, round 2.*

</details>

<details>
<summary><b>The VirtualBox problem (3 pictures)</b></summary>

<img src="screenshots/windows/07d-official-vm-failed-start-3.png" alt="Official run, failed start 3: the VM is stuck at “Loading essential drivers”" width="700">

*Official run, failed start 3: the VM is stuck at “Loading essential drivers”.*

<img src="screenshots/windows/08a-vm-boot-hang.png" alt="The same kind of hang before the official run" width="700">

*The same kind of hang before the official run.*

<img src="screenshots/windows/08b-timer-lag-log.png" alt="VirtualBox log of another start: it runs on the Windows hypervisor and shows a 134 s timer lag" width="700">

*VirtualBox log of another start: it runs on the Windows hypervisor and shows a 134 s timer lag.*

</details>


## Setup

We used Windows 11 Pro, WSL 2, Docker Desktop 4.102.0, VirtualBox 7.2.24, Python 3.15 and ApacheBench 2.3 (`ab.exe`). Run the commands in PowerShell from the project folder.

**Container**

```powershell
docker build -t vm-docker-benchmark:windows-1.0 -f docker/Dockerfile web/
docker create --name benchmark-container-win --cpus=2 --memory=2g --memory-swap=2g --restart=no -p 127.0.0.1:8080:80 vm-docker-benchmark:windows-1.0
```

A new build can install newer package versions than ours.

**VM**

1. Create a VirtualBox VM named `benchmark-vbox`: 2 CPUs, 2048 MiB memory, 12 GiB dynamic disk, NAT network.
2. Forward `127.0.0.1:8081` to port 80 and `127.0.0.1:2222` to port 22.
3. Install Ubuntu Server 24.04 with the user `ubuntu` and an SSH key at `~/.ssh/vm_benchmark_win`.
4. Copy `web/index.html`, `web/nginx.conf` and the scripts `vm-step-a.sh`, `vm-step-b.sh` and `vm-updates.sh` from `windows/scripts/` into one folder in the VM. Then run there:

```bash
sudo bash vm-step-a.sh        # swap off, install Sysbench
sudo bash vm-step-b.sh        # install Nginx, copy the page and the config
sudo bash vm-updates.sh off   # no automatic updates during the test
```

**On another PC** some fixed values must be changed: the path of `ab.exe` (`D:\tools\apache-ab\ab.exe`) in `run_benchmarks.py`, the project path in `START_OFFICIAL_RUN.bat`, and the saved VM settings in `windows/metadata/stall-trials/baseline-showvminfo.txt`. The script compares the VM with these settings and stops if they differ.

## How to run

**Look at the two pages**

```powershell
docker start benchmark-container-win
& "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe" startvm benchmark-vbox --type headless
```

Open <http://127.0.0.1:8080/> (container) and <http://127.0.0.1:8081/> (VM). The VM needs about 21 s and can get stuck. Stop both before a benchmark:

```powershell
docker stop benchmark-container-win
& "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe" controlvm benchmark-vbox acpipowerbutton
```

**Benchmark**

```powershell
python windows/scripts/run_benchmarks.py --check         # start both once and test them, not a result
python windows/scripts/run_benchmarks.py --run --pilot   # one trial round, not a result
python windows/scripts/run_benchmarks.py --run           # full run with 5 rounds
```

Keep Docker Desktop open and close other programs. Our full run took 48 minutes. Every run gets its own new folder in `results/windows/`, so old results are not overwritten.

**Check our results again** (this does not start the VM or the container)

```powershell
python windows/scripts/validate_run.py results/windows/windows-20261231-160907 <output folder>
python windows/scripts/verify_results_doc.py
```

## Folder guide

| Folder or file | What is inside |
|---|---|
| `docs/` | Results document (Word and PDF), project handover, old Linux commands |
| `results/windows/windows-20261231-160907/` | Raw logs and CSV files of the official run |
| `results/windows/` (other folders) | Checks, pilots and stopped runs. Kept, but not used in the results |
| `graphs/windows/` | The 7 graphs of the results document |
| `screenshots/windows/` | Screenshots of the setup and the official run |
| `windows/scripts/` | Scripts for the benchmark, the checks and the document |
| `windows/metadata/` | Versions, settings, test logs, validation and security inspection |
| `windows/PROGRESS.md` | Work log with every step, problem and change of plan |
| `web/`, `docker/` | The web page, the Nginx config and the Dockerfile, used by both studies |
| `benchmarks/`, `vm/` | Files of the Linux study. They do not run on Windows |

## Credit

- **Windows study (this repository):** Istiak Ahmed
- **Linux study (KVM and Docker Engine):** Sayed Bin Fahad, <https://github.com/Fa-had/vm-vs-docker>

The web page, the Nginx config, the Dockerfile and the test method come from the Linux project. Its commands are in [docs/LINUX_COMMANDS.md](docs/LINUX_COMMANDS.md). The two studies used different PCs, so their numbers must not be compared directly as "Windows against Linux".
