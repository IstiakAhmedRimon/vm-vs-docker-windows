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
