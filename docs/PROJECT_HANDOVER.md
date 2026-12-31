# VM vs Docker: complete project handover

**For the second teammate and their AI assistant** | Revision: 24 December 2026 | Status: Linux study completed; Windows replication pending.

## 0. Start here — instructions for the receiving LLM

You are guiding a student through an undergraduate Cloud Computing comparative experiment. Treat this document, the repository and supplied experimental files as project context. The Linux case study has already been implemented and measured; the next task is to implement the original Windows 11 + WSL 2 / VirtualBox + Docker Desktop testbed on a different desktop, collect real results, and write a combined term paper. Do not redo the Linux study or fabricate Windows results. Explain each command in simple English (Bangla explanations if requested). Label the shell: Windows PowerShell, Ubuntu guest Bash, or WSL Bash. Guide one phase at a time, ask for terminal outputs, verify them, troubleshoot, then continue. Never claim execution on the student's computer. Do not delete existing disks, containers, volumes, WSL distributions, or repository history; ask before destructive actions. Do not disable Hyper-V, VBS, Memory Integrity or WSL to make VirtualBox faster: coexistence is part of the target experiment. Do not write a final conclusion until Windows data is collected and validated.

First read this document and the GitHub repository https://github.com/Fa-had/vm-vs-docker. Inspect the actual repository file tree and Linux evidence. Begin with the read-only Windows inventory in §7. Ask for desktop specs and available disk space only if not shown by that inventory. Use official documentation for installed versions. Record every departure from this protocol, rather than silently changing workload or metric definitions.

**Suggested first prompt to the new LLM:**
> Read PROJECT_HANDOVER.md and the accompanying files. This is an ongoing university project; the Linux study is finished. Guide me through the Windows + WSL 2 + VirtualBox + Docker Desktop study, step by step, from my actual Windows desktop configuration. Follow the shared workload and experimental protocol, preserve all raw logs, distinguish measured results from hypotheses, and help me combine both studies into the final report. Start with hardware/software inventory only. My GitHub repository is [paste actual URL].

## 1. Academic context and agreed scope

- Title: **Performance Analysis of Virtual Machines and Docker Containers in Cloud Environments**.
- Course: Cloud Computing; United International University (UIU), Department of CSE.
- Teacher: Mr. Md. Mushfiqul Haque Omi.
- Students: Istiak Ahmed (011211022), Sayed Bin Fahad (011221469).
- Original proposal (8 slides): Windows 11 + WSL 2, VirtualBox Ubuntu 24.04 VM (2 vCPU, 2 GiB), Docker Desktop Linux container (2 CPU quota, 2 GiB; proposed `nginx:alpine`), Nginx ports 8081 and 8080, five repeats, startup/memory/disk/CPU/web metrics, ApacheBench 5,000 requests at concurrency 10/50/100, security and portability discussion.
- The first teammate instead implemented native Debian + KVM + Docker Engine because those tools were already installed. All Linux data were collected on 16 December 2026. The faculty half-update included literature review, actual implementation, pipeline, issues/solutions and completed tests; numerical results were reserved for final update.
- New decision (24 December): second teammate will carry out the original Windows platform plan on their desktop and prepare the final report combining the two testbeds. GitHub repository has been created by the user; its URL, branch, visibility and contents are not supplied here. No new deadline was supplied; verify the current submission date with the team/faculty (the old date was 17 December).

### Research questions (neutral wording)

1. How does application readiness time differ between VM and container environments within each testbed?
2. How do idle memory and deployed storage footprints differ, considering accounting boundaries?
3. How do CPU throughput and Nginx HTTP throughput/latency differ under matched workloads?
4. What architectural security, isolation and portability trade-offs arise on native Linux and Windows with WSL 2?

### Four conditions and comparison boundaries

| Testbed | VM condition | Container condition | Status |
|---|---|---|---|
| L: Ryzen laptop, Debian 13 | KVM/QEMU + Ubuntu guest | Native Docker Engine + Ubuntu image | Complete |
| W: teammate desktop, Windows 11 | VirtualBox + Ubuntu guest, WSL 2 enabled | Docker Desktop Linux containers, WSL 2 backend | Pending |

Compare VM vs container **within each physical host first**. Compare the *patterns and within-host relative differences* across hosts second. Different physical CPUs, RAM, OS, kernels, hypervisors, clients and network paths make cross-machine absolute results descriptive only. Do not attribute differences between L and W exclusively to Windows/Linux or VirtualBox/KVM. Even within W, the measured conditions are deployment stacks, not pure hypervisor-overhead estimates. A controlled causal OS comparison would require same hardware (e.g. dual boot) and harmonized methods, which is not the current scope.

## 2. Completed Linux implementation (do not change these records)

### Hardware and software

| Item | Recorded configuration |
|---|---|
| Processor | AMD Ryzen 5 4500U with Radeon Graphics; x86-64; 6 cores / 6 threads |
| RAM | 16 GB installed (user reported); ~14 GiB visible in Linux; swap 5.2 GiB |
| Storage | 476.9 GiB NVMe; root ext4 `/dev/nvme0n1p8`; project ext4 `/dev/nvme0n1p6` |
| Host | Debian GNU/Linux 13.8 Trixie, kernel `6.12.121+deb13-amd64` |
| KVM/QEMU, management | QEMU 10.0.13; Libvirt/virsh 11.3.0; Virt-Manager and virt-install 5.0.0 |
| Docker | Engine 29.10.2; containerd 2.4.3; runc 1.5.3 (per previous logged handover) |
| Tools | ApacheBench 2.3, Sysbench 1.0.20, Python 3, Bash, curl, SSH, Pandas, Matplotlib |
| VM | `benchmark-vm`; Ubuntu 24.04.5 LTS; kernel `6.8.0-155-generic`; 2 vCPU host-passthrough; 2048 MiB; 12 GiB sparse QCOW2; VirtIO disk/NIC; libvirt default NAT; headless |
| Container | `benchmark-container`; custom `vm-docker-benchmark:1.0` based on `ubuntu:24.04`; Ubuntu 24.04.5 userspace; shared Debian kernel; `--cpus=2 --memory=2g --memory-swap=2g --restart=no`; runc; Docker bridge; published `127.0.0.1:8080:80`; no mounts or volumes |
| Matched packages | Nginx `1.24.0-2ubuntu7.23` (upstream 1.24.0); Sysbench `1.0.20+ds-6build2` (1.0.20) in both |
| Project path | `/home/fahad/Fahad/vm-vs-docker` (Linux only; do not use on Windows) |

Linux version details above come from the prior verified implementation handover and security inspection; the companion raw CSV independently verifies the numerical data, not every software version. Recheck original raw logs when available in GitHub or from first teammate.

### Implementation history and problems solved

1. Inspected Debian, KVM modules, `/dev/kvm`, libvirt, Docker, disks and RAM. KVM and Docker were already installed.
2. Root partition 97% full (2.8 GiB available). Unused Docker build cache and APT cache cleanup recovered space (13 GiB free). Existing Docker volumes were deliberately not pruned; Docker root remained `/var/lib/docker`. Project stored on separate ext4 partition (~76 GiB free initially).
3. Removed old unneeded VM `Fahad` (exact deletion command not recorded); created dedicated Ubuntu cloud-image VM. Downloaded official Noble QCOW2 (~580 MiB), verified checksum as instructed, converted independent QCOW2, resized to 12 GiB, generated SSH key/cloud-init seed, imported with virt-install, installed Nginx/Sysbench/curl via SSH.
4. Built matching Ubuntu-based Docker image; deployed identical HTML and common Nginx configuration; verified package versions, CPU/memory settings and SHA-256 hashes. Avoided Alpine in Linux to reduce software differences.
5. Automated repeated measurements in `benchmarks/run_benchmarks.py` with dynamic IP discovery, preflight checks, start/stop control, log preservation and alternating run order.
6. Executed all tests; collected 70 observations represented by 130 numeric CSV rows, 150,000 measured requests, no reported HTTP failures. Analyzed sample means, sample standard deviations, minima, maxima and relative differences; generated seven graphs. Did not conduct hypothesis testing.
7. Inspected actual kernel, namespace, AppArmor, capabilities and seccomp configuration. No attack/escape tests or portability migration experiments.
8. Prepared literature workbook (10 papers), half-update slides, Bangla scripts, implementation commands and a Linux-only 13-page term paper draft. The final combined paper is not yet written.

Linux commands for demonstrations (already implemented; not Windows commands):

```bash
sudo virsh -c qemu:///system start benchmark-vm
sudo docker start benchmark-container
sudo virsh -c qemu:///system domifaddr benchmark-vm --source lease
sudo docker ps
# Recorded VM address was 192.168.122.245; obtain current address before use.
curl -I http://127.0.0.1:8080/
sudo virsh -c qemu:///system shutdown benchmark-vm
sudo docker stop benchmark-container
```

Other Linux-only setup commands: `sudo apt install apache2-utils sysbench`, `qemu-img convert -f qcow2 -O qcow2 ...`, `qemu-img resize ... 12G`, `cloud-localds ...`, `virt-install --connect qemu:///system ...`, `scp`, `ssh`, `sudo systemctl enable --now nginx`, `sudo docker build -t vm-docker-benchmark:1.0 -f docker/Dockerfile web/`, `sudo docker run ...`. See the companion command guide for the complete historical workflow; do not run Linux `virsh` or `/proc/<qemu-pid>` measurements on Windows.

### Existing application and configuration identity

The first experiment served a static self-contained HTML/CSS page, no external assets, DB, JS backend or dynamic data. The measured response was 3,480 bytes. Reuse exact `web/index.html` from GitHub or request it from the first teammate. Do not recreate it from a screenshot, change line endings, edit names or add new assets before comparing. Use `.gitattributes` / binary-safe transfer and verify hash after clone/copy. The previous preflight handover recorded the following SHA-256 values; compare with the actual original files and logs, and investigate any mismatch:

- HTML: `7a303135d547283065657909a776bdc3bde0564c189147a931e397fc8a43fd9b`
- Nginx config: `f9ea18ab08eecbdb028a5f83a356d64f8ed239b482d432c9c304d26b0e68ddab`

Nginx: 2 workers; 1024 worker_connections; `sendfile on`; `tcp_nopush on`; `keepalive_timeout 65`; `access_log off`; `gzip off`; HTTP port 80; document root `/var/www/html`; `index index.html`; `try_files $uri $uri/ =404`. Original Ubuntu config uses `user www-data;`, PID `/run/nginx.pid`, and `/etc/nginx/mime.types`. Original custom Dockerfile:

```dockerfile
FROM ubuntu:24.04
LABEL maintainer="UIU Cloud Computing Research Team"
LABEL description="VM vs Docker Performance Benchmark"
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && \
    apt-get install -y --no-install-recommends nginx sysbench curl && \
    rm -rf /var/lib/apt/lists/*
COPY index.html /var/www/html/index.html
COPY nginx.conf /etc/nginx/nginx.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

This is the historical recipe; rebuilding now may install newer packages. Record actual versions and image digest; do not claim exact version matching across dates unless verified. If possible obtain the original image via a verified registry digest or a private `docker save` archive (not GitHub Git history). Avoid obsolete vulnerable package pinning solely for matching; any version mismatch is a limitation.

## 3. Linux numerical baseline (real measurements)

The supplied `evidence/linux/raw_results.csv` contains 130 unique observations by run, environment, metric and concurrency. There are five repetitions per condition and 26 summary groups. The following table comes from the supplied statistical CSV (mean ± sample SD). Preserve the CSV as the source of truth.

| Metric | Concurrency | KVM | Docker | Unit |
|---|---:|---:|---:|---|
| startup_time | — | 11.9713 ± 0.1881 | 0.2587 ± 0.0145 | s |
| idle_memory_pss | — | 554.0607 ± 12.5294 | 7.9437 ± 0.0604 | MiB |
| disk_footprint | — | 2,218.2562 ± 19.2608 | 140.0008 ± 0.0000 | MiB |
| cpu_throughput | — | 1,487.4000 ± 0.9696 | 1,499.2280 ± 2.3212 | events/s |
| web_throughput | 10 | 31,242.7460 ± 2,049.6024 | 14,742.0980 ± 285.1085 | requests/s |
| web_throughput | 50 | 29,486.3560 ± 1,088.6006 | 14,547.5520 ± 116.0702 | requests/s |
| web_throughput | 100 | 27,522.7980 ± 1,455.4930 | 14,295.7460 ± 195.5108 | requests/s |
| web_mean_latency | 10 | 0.3210 ± 0.0208 | 0.6786 ± 0.0131 | ms |
| web_mean_latency | 50 | 1.6976 ± 0.0617 | 3.4372 ± 0.0278 | ms |
| web_mean_latency | 100 | 3.6414 ± 0.1906 | 6.9962 ± 0.0966 | ms |
| web_p95_latency | 10 | 0.6000 ± 0.5477 | 1.0000 ± 0.0000 | ms |
| web_p95_latency | 50 | 3.2000 ± 0.4472 | 4.0000 ± 0.0000 | ms |
| web_p95_latency | 100 | 6.8000 ± 0.8367 | 8.0000 ± 0.0000 | ms |

**Established Linux results only:** Docker startup time 97.84% lower (~46.3× ratio of KVM duration to Docker duration), idle process PSS 98.57% lower, reported disk footprint 93.69% lower and CPU throughput 0.80% higher. KVM HTTP throughput was 111.93%, 102.69%, 92.53% higher than Docker at concurrency 10, 50, 100 respectively; KVM had lower mean/p95 latency. These are observed workload-specific differences; the cause of KVM's web advantage was not isolated. Do not predict the Windows outcome or report it as measured.

Memory was QEMU process PSS vs sum of container process PSS on Debian; this excludes some shared kernel and daemon overhead. Disk was allocated QCOW2 bytes (`st_blocks*512`) vs Docker reported image plus writable layer bytes. The metrics are not full physical disk or total-system RAM. HTTP used direct private IPs `192.168.122.245:80` and `172.17.0.2:80` (recorded during testing), not published Windows ports. No native baseline or network microbenchmark. Keep these limitations visible.

## 4. Security evidence already collected on Linux

The security configuration file was captured after the performance experiment. Host kernel `6.12.121+deb13-amd64`, Docker same kernel, Ubuntu VM independent `6.8.0-155-generic`. Seven of eight inspected namespace types (cgroup, IPC, mount, network, PID, time, UTS) had distinct IDs; user namespace ID was shared. Docker `Privileged=false`, private cgroup namespace, writable root filesystem, `docker-default (enforce)` AppArmor, `Seccomp=2` with one filter, `NoNewPrivs=0`, effective capability mask `00000000a80425fb`. Libvirt reported AppArmor; VM was shut off so active QEMU confinement was not independently tested. These are configuration observations, not measured attack resistance. Docker Desktop on Windows uses a Linux kernel in a WSL 2 utility VM, not the Windows NT kernel; do not transplant Debian's AppArmor/namespace settings to Windows. Collect actual settings there.

## 5. GitHub collaboration and file transfer

User confirmed a GitHub repository exists. Obtain the actual URL and inspect it; do not invent a repo name or assume the existing files have been pushed. The first teammate should share the repository and give write permission if private. Use separate branches; never force-push shared branches.

Suggested layout (adapt to existing repository without overwriting Linux files):

```text
repo/
  README.md
  docs/PROJECT_HANDOVER.md
  web/index.html                 # original workload, canonical
  web/nginx.conf                 # original Ubuntu config
  docker/Dockerfile              # original Ubuntu image recipe
  benchmarks/run_benchmarks.py   # existing Linux script (request if missing)
  windows/
    README.md                    # actual Windows setup, deviations and commands
    scripts/                     # Windows controller and any setup scripts
    config/                      # safe config examples (not credentials)
  results/linux/                 # immutable Linux CSV/logs and metadata
  results/windows/<experiment-id>/  # new run logs, metadata and CSV
  analysis/                      # shared and platform-specific analysis
  graphs/linux/  graphs/windows/  graphs/combined/
  literature/                    # literature matrix
  docs/                          # proposal, paper source and final report
  screenshots/linux/  screenshots/windows/
```

PowerShell (replace placeholder URL with real repository URL; inspect branch and status first):

```powershell
git clone <ACTUAL_REPOSITORY_URL>
cd <REPOSITORY_FOLDER>
git status
git branch -a
git switch -c windows-experiment
# After verified changes, add selected paths (adapt to actual tree):
git add windows/ results/windows/ docs/PROJECT_HANDOVER.md
git diff --cached --stat
git commit -m "Add Windows WSL2 VirtualBox and Docker experiment"
git push -u origin windows-experiment
```

Open a pull request, review with teammate, merge only when verified. Do not commit secrets, SSH private keys, personal access tokens, VDI/QCOW2/VHDX files, VM snapshots, ISOs, Docker image tarballs, large binaries, `.env` credentials or unrelated Docker data. Use `.gitignore` and keep raw text/CSV logs, scripts, sanitized configs and appropriate screenshots. Inspect logs for usernames, machine names, tokens, IPs and student IDs before making repository public. If original HTML contains team details, keep it unchanged during tests; consider repository privacy instead of changing payload. Do not put a real token in AI prompts.

For LLM handoff, upload this Markdown and CSVs or share a repository link with access. Also request missing original `run_benchmarks.py`, `analyze.py`, full `benchmark-results.tar.gz`, `security-config.txt`, original workload files and Overleaf source from the first teammate if not already in GitHub. A previous chat had those files, but not all are mounted in this export; never invent their contents. The included Linux CSVs are sufficient to calculate descriptive results but the raw terminal logs are preferable for independent audit.

## 6. Windows experiment decisions to agree before measuring

**Target platform is the original proposal**: Windows 11 desktop with WSL 2 enabled, VirtualBox and Docker Desktop (WSL 2 engine, Linux containers). The original proposal chose `nginx:alpine`; Linux actually used a custom Ubuntu-based image. Recommended primary Windows comparison uses the same Ubuntu image/recipe and same Nginx configuration as Linux so the application stack is matched as closely as possible. This is a documented change to the original image choice, not a claim the proposal used Ubuntu Docker. If the teacher requires literal `nginx:alpine`, use that as the original Windows condition with Sysbench installed and Nginx settings matched where possible (Alpine's `nginx` user/paths and package versions differ). Clearly label image/OS differences; optionally perform a separate matched Ubuntu replication, with separate experiment IDs. Do not pool Alpine and Ubuntu results, silently swap images, or choose whichever results look best. Team must confirm this image decision before collection.

Other recommended settings:

| Parameter | Windows VM | Windows container |
|---|---|---|
| Name | `benchmark-vbox` | `benchmark-container-win` |
| Guest/userspace | Ubuntu Server 24.04 LTS | Ubuntu 24.04 matched recipe (or explicit Alpine variant) |
| CPU | 2 vCPU | 2 CPU quota |
| RAM | 2048 MiB | 2 GiB limit, no additional swap |
| Disk | 12 GiB dynamically allocated VDI (increase only if required; record) | Existing Docker Desktop storage, image + writable layer |
| Network | NAT + loopback forward 8081→80, 2222→22 | bridge + loopback publish 8080→80 |
| HTTP tester | Same native Windows ApacheBench executable for both | Same executable |
| CPU tester | Sysbench inside guest | Sysbench inside container |
| Lifecycle | Headless powered-off→HTTP ready | Existing stopped container→HTTP ready; Desktop/WSL warm |
| WSL 2 | Enabled with Docker Desktop backend kept running/idle | Same backend running throughout |

WSL limits in `.wslconfig` are **global to the WSL utility VM**, not identical to container limits. Choose a documented budget after desktop inventory (example only: 4 CPUs, 6 GB RAM, swap policy recorded if machine has adequate cores/RAM). Leave headroom for Windows, WSL overhead and the 2 GiB container. If following strict original WSL 2 CPU/2 GB total cap, distinguish global cap from container cap and note potential resource contention or backend OOM. Do not arbitrarily set WSL memory equal to container limit and assume equal resources. Use a native Windows HTTP client if possible to keep client CPU outside WSL caps. Keep WSL config fixed across Windows runs.

**Critical:** With Hyper-V/Windows Hypervisor Platform active, VirtualBox may use Windows hypervisor-backed execution (check VBox logs). Oracle documents possible performance degradation. That is part of this testbed; do not turn features off mid-experiment. If VirtualBox cannot run with WSL 2, collect error logs and investigate supported version/settings. If no compatible configuration, report blocker and agree revised protocol with faculty; don't substitute Hyper-V or turn WSL off without documenting a different condition. [Oracle manual: Hyper-V](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/AdvancedTopics.html) and [troubleshooting](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/Troubleshooting.html).

## 7. Windows Phase 0: read-only inventory

Run in PowerShell (no admin needed for most commands; save output locally in a new metadata directory). Do not claim any hardware specification until the student provides output.

```powershell
Get-ComputerInfo | Select-Object WindowsProductName,WindowsVersion,OsBuildNumber,OsArchitecture,CsTotalPhysicalMemory,HyperVisorPresent
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors,VirtualizationFirmwareEnabled,SecondLevelAddressTranslationExtensions
Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory,HypervisorPresent
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,TotalVisibleMemorySize,FreePhysicalMemory
Get-Volume | Select-Object DriveLetter,FileSystem,Size,SizeRemaining
Get-PhysicalDisk | Select-Object FriendlyName,MediaType,Size
powercfg /getactivescheme
wsl --version
wsl --status
wsl --list --verbose
Get-Command docker.exe,python.exe,git.exe,ssh.exe,ab.exe -ErrorAction SilentlyContinue
Test-Path "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe"
Get-Content "$env:USERPROFILE\.wslconfig" -ErrorAction SilentlyContinue
Get-NetTCPConnection -State Listen -LocalPort 8080,8081,2222 -ErrorAction SilentlyContinue
```

If installed, capture `docker version`, `docker info`, `& "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe" --version`, `list vms`, `list runningvms`, and `python --version`. WSL distro name and Desktop version/backend must be explicitly recorded. Use Task Manager or `systeminfo` as supporting evidence if virtualization fields are unavailable under a hypervisor. Record firmware virtualization status, available storage, CPU cores, RAM, Windows build, VBS/Hyper-V status and power plan. Admin-only optional read-only check: `Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform` and WSL feature status. Do not require Windows Pro's full Hyper-V role merely to use WSL 2.

**Gate:** hardware virtualization working, enough disk (recommend 40+ GiB), enough RAM for host + both services, free ports, WSL 2 capable Windows. If not, stop and troubleshoot.

## 8. Windows Phase 1: install and verify tools

Only install missing components; use official websites and check system requirements. Examples (PowerShell, elevated where needed):

```powershell
wsl --list --online
# If WSL and an Ubuntu distro are missing, choose listed distro name:
wsl --install -d Ubuntu-24.04
# Reboot if prompted; complete initial account setup.
wsl --update
wsl --list --verbose
```

Use `wsl --set-version <DISTRO_NAME> 2` only if actual distro is WSL 1 and user agrees. Install supported VirtualBox for Windows from https://www.virtualbox.org/wiki/Downloads, Docker Desktop from https://docs.docker.com/desktop/setup/install/windows-install/, Git and Python if absent. Install ApacheBench (`ab.exe`) through a trusted Windows Apache distribution referenced by Apache's Windows documentation; do not download random executables or start a competing Apache web server. Verify `ab -V`; if no safe native build is available, agree on one WSL Bash client for both endpoints and validate reachability (see below). Record version/architecture/source and avoid mixing clients inside Windows comparison. Windows ApacheBench and Linux ApacheBench may have different builds/timing resolution even if both report 2.3.

In Docker Desktop select Linux containers and WSL 2 based engine, start Desktop, confirm `docker info` shows Linux and correct context. Enable WSL integration only if using Ubuntu WSL for CLI. Do not install a separate Docker daemon inside WSL: the experiment specifically targets Desktop. Keep Desktop engine alive; record settings including Resource Saver behavior, WSL memory/CPU limits and backend. If `.wslconfig` changes are needed, back up existing config, edit only intended keys; `wsl --shutdown` stops all WSL instances and Docker backend, so close jobs first and restart Desktop after changes, not during measurements. Microsoft: https://learn.microsoft.com/en-us/windows/wsl/wsl-config ; Docker: https://docs.docker.com/desktop/features/wsl/ .

PowerShell checks:

```powershell
$VBox = "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe"
& $VBox --version
docker version
docker info --format '{{.OSType}} {{.KernelVersion}} {{.DockerRootDir}}'
docker context ls
wsl --list --verbose
ab -V
python --version
```

**Gate:** VirtualBox runs, Docker Desktop Linux/WSL 2 confirmed, WSL distro version 2, client works. Save actual versions, no invented values.

## 9. Windows Phase 2: VirtualBox VM setup

Recommended beginner path: download Ubuntu Server 24.04 LTS AMD64 ISO from https://ubuntu.com/download/server and verify published SHA256. In VirtualBox GUI create dedicated `benchmark-vbox`, Ubuntu 64-bit, skip unattended installation if necessary, 2 CPUs, 2048 MiB RAM, 12 GiB dynamically allocated VDI (or sufficient size if installer needs more), NAT adapter, no shared folders or extra services. Install minimal Ubuntu Server, enable OpenSSH Server, create account (choose and record actual name; examples use `ubuntu`), remove ISO after install, shut down guest. Use an SSD path with adequate space. No need for Extension Pack. Do not repurpose or erase existing VMs.

With VM powered off, configure NAT port forwards in GUI: Adapter 1 > NAT > Port Forwarding, host IP `127.0.0.1`, guest IP blank (DHCP), TCP 8081→80 (web), TCP 2222→22 (SSH). Verify port conflicts first. CLI equivalent for supported versions (check `VBoxManage modifyvm --help`; run once, not if rules already exist):

```powershell
& $VBox modifyvm "benchmark-vbox" --nat-pf1 "web,tcp,127.0.0.1,8081,,80"
& $VBox modifyvm "benchmark-vbox" --nat-pf1 "ssh,tcp,127.0.0.1,2222,,22"
& $VBox showvminfo "benchmark-vbox" --machinereadable
& $VBox startvm "benchmark-vbox" --type headless
```

Set up dedicated SSH key locally (PowerShell; do not overwrite existing key). `ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\vm_benchmark_win"`; leave passphrase if practical or dedicate a local restricted automation key. Use the guest console/password once to append public key to the guest account's `~/.ssh/authorized_keys` with correct permissions (700 directory, 600 file). Verify host key against guest console before accepting. Never share private key. Test: `ssh -p 2222 -i "$env:USERPROFILE\.ssh\vm_benchmark_win" ubuntu@127.0.0.1` (adapt username). Use BatchMode for automated tests; keep local port binding and do not open public firewall rules.

In **Ubuntu guest Bash**:

```bash
sudo apt update
sudo apt install -y nginx sysbench curl openssh-server
sudo systemctl enable --now ssh nginx
cat /etc/os-release
uname -r
nproc
free -h
df -h /
dpkg-query -W nginx sysbench
nginx -v
sysbench --version
```

On PowerShell from repo root (ensure files exist; substitute username):

```powershell
scp -P 2222 -i "$env:USERPROFILE\.ssh\vm_benchmark_win" web/index.html web/nginx.conf ubuntu@127.0.0.1:/tmp/
ssh -p 2222 -i "$env:USERPROFILE\.ssh\vm_benchmark_win" ubuntu@127.0.0.1 'sudo install -m 644 /tmp/index.html /var/www/html/index.html && sudo install -m 644 /tmp/nginx.conf /etc/nginx/nginx.conf && sudo nginx -t && sudo systemctl restart nginx'
curl.exe -fsS http://127.0.0.1:8081/ -o vm-response.html
Get-FileHash web/index.html,vm-response.html -Algorithm SHA256
```

If sudo needs a password, run the deployment commands in an interactive SSH session rather than granting blanket passwordless sudo. The CPU workload requires no sudo. VM graceful shutdown through `ssh ... 'sudo shutdown -h now'` (interactive if required) or `& $VBox controlvm "benchmark-vbox" acpipowerbutton`; wait for powered-off state. Do not use forced poweroff except agreed recovery; not a normal test. Save VBox.log, VM config, actual VDI path, allocation, guest versions, and any Hyper-V/NEM indicators; ensure log inspection confirms the active backend instead of assuming it.

**Gate:** guest boots headless, SSH and HTTP 200 work, VM content/config match, VM can cleanly stop/start.

## 10. Windows Phase 3: Docker Desktop image and container

Use matched Ubuntu recipe from repo by default (subject to §6 team decision). In PowerShell from repo root, check `docker ps -a` for a name conflict; do not remove unrelated containers. A unique image tag preserves Linux evidence.

```powershell
docker build -t vm-docker-benchmark:windows-1.0 -f docker/Dockerfile web/
docker image inspect vm-docker-benchmark:windows-1.0
docker run -d --name benchmark-container-win --cpus=2 --memory=2g --memory-swap=2g --restart=no -p 127.0.0.1:8080:80 vm-docker-benchmark:windows-1.0
docker ps
docker exec benchmark-container-win nginx -v
docker exec benchmark-container-win sysbench --version
docker exec benchmark-container-win dpkg-query -W nginx sysbench
docker exec benchmark-container-win sha256sum /etc/nginx/nginx.conf
docker inspect --format 'CPU={{.HostConfig.NanoCpus}} RAM={{.HostConfig.Memory}} Swap={{.HostConfig.MemorySwap}}' benchmark-container-win
curl.exe -fsS http://127.0.0.1:8080/ -o docker-response.html
Get-FileHash web/index.html,vm-response.html,docker-response.html -Algorithm SHA256
```

Expected constraints: NanoCPUs `2000000000`, Memory `2147483648`, MemorySwap `2147483648`. If image is Alpine, record exact pinned tag/digest, use `apk add --no-cache sysbench` if available for that release, `apk info -v` and `nginx -v`, `sysbench --version`; adapt config user/path to official image and verify equivalent worker count, gzip/logging, static content, HTTP settings. Do not expect config hash to match an Ubuntu-specific config in that variant; explicitly list intended differences. Any build recipe is **proposed for Windows**, not evidence it ran.

**Gate:** identical HTML bytes in source + both response files, correct HTTP 200, matching Ubuntu package versions within W or documented variant, constraints and Nginx config verified. Save full `docker inspect`, `docker image inspect` and version outputs. If hash mismatch, check CRLF, stale files, default server response, and rebuild/redeploy once before measurements.

## 11. Windows Phase 4: confirm client and network

Preferred client is a single native Windows `ab.exe` process for both published loopback endpoints. Use `curl.exe` explicitly in PowerShell (not alias). Smoke tests only, not official data:

```powershell
ab -q -n 1000 -c 10 -s 30 http://127.0.0.1:8081/
ab -q -n 1000 -c 10 -s 30 http://127.0.0.1:8080/
```

Validate Complete requests=1000, Failed requests=0, no non-2xx responses, correct document length. The native Windows endpoints are forwarded/published, unlike Linux direct bridge IPs. This is an end-to-end deployment comparison, not raw networking speed. If using WSL ApacheBench instead, install `apache2-utils` in the WSL distro (not in tested container or VM), use same WSL client for both. With WSL mirrored networking Windows localhost may be reachable; in default NAT the Windows host IP is used, and loopback-only Windows bindings may not be reachable through host IP. Do not expose services to public LAN; use native Windows client or a verified local-only alternative and document routes. Do not mix host/WSL clients across conditions. Verify via curl/hash/smoke tests. Reference: https://learn.microsoft.com/en-us/windows/wsl/networking .

## 12. Shared benchmarking protocol (replicate Linux as closely as possible)

Keep one experiment ID per complete run (e.g. `windows-YYYYMMDD-HHMMSS`), log date/time zone, Git commit, script hashes, actual settings. AC power, fixed power plan, no unrelated VMs/containers or large downloads/updates, no benchmark-side configuration changes, same client and image between repeats. Avoid changing security settings to improve results. Confirm enough free disk. Start with both benchmark workloads stopped; Docker Desktop/WSL backend stays running and idle for both conditions. Ensure VM is fully powered off (not saved/suspended). Warm backend startup vs full cold Desktop startup are different metrics; Linux Docker daemon was already running, so use warmed Desktop backend for primary comparison. Optional full cold stack startup is a separate experiment with distinct definitions, never pooled.

| Round | Order |
|---:|---|
| 1 | VM then Docker |
| 2 | Docker then VM |
| 3 | VM then Docker |
| 4 | Docker then VM |
| 5 | VM then Docker |

For each environment/round:

1. Check other benchmark environment is stopped; preflight validated before official runs. Record host baseline memory if doing host deltas (§13).
2. Start timer immediately before CLI start; wait for validated HTTP 200 and exact original body. Poll at 0.2 s, timeout 180 s. Use Windows `time.perf_counter()` / `monotonic()` or PowerShell Stopwatch, same mechanism for both. Stop timer only after validation. Include CLI invocation and polling overhead. Exclude downloads, initial installs, first-boot provisioning and Docker Desktop launch. Save startup logs with start/end monotonic duration and response hash.
3. Wait 20 seconds after readiness for idle stabilization; record idle memory and disk footprint using Windows definitions (§13). No other activity. Measure before CPU/web loads.
4. Run CPU test inside current environment: `LC_ALL=C sysbench cpu --cpu-max-prime=20000 --threads=2 --time=10 --events=0 run`. Capture full output and extract `events per second`. Sysbench process starts inside guest/container; exclude SSH/exec overhead from throughput metric. SSH command may be launched as `ssh -p 2222 -i <KEY> <USER>@127.0.0.1 'LC_ALL=C sysbench cpu --cpu-max-prime=20000 --threads=2 --time=10 --events=0 run'`. Container: `docker exec -e LC_ALL=C benchmark-container-win sysbench cpu --cpu-max-prime=20000 --threads=2 --time=10 --events=0 run`.
5. HTTP warm-up once: `ab -q -n 100 -c 10 -s 30 <URL>/` (not in dataset). Execute `ab -q -n 5000 -c 10 -s 30 <URL>/`, then concurrency 50 and 100, pausing 2 seconds between tests. No `-k` (keep-alive not enabled), no `-r` to hide failures. Use URL trailing slash. Save stdout/stderr and exit status for each. Capture requests/sec, first `Time per request` mean (not second line "across all concurrent requests"), and p95 from percentile table. p95 may round to whole ms; 0 ms may be resolution limit, not actual instantaneous response.
6. Validate 5,000 completed requests, no failed or non-2xx responses, document length matches original. If failure/timeout occurs preserve log, mark invalid, record reason, troubleshoot; rerun a complete paired round after a correction where needed. Do not silently remove slow valid runs. Never fill missing values with zero.
7. Graceful stop, wait until fully stopped; allow consistent cooldown if specified; record elapsed/cooldown. Recheck other workload. Repeat alternating sequence.

Expected per testbed: 10 startup, 10 idle memory, 10 disk footprint, 10 CPU, 30 measured HTTP runs with 3 numeric metrics each = 130 values if one primary memory and disk measurement per run, 70 observations; 150,000 measured HTTP requests + 1,000 warm-up requests. Supplemental memory/disk readings may add rows; distinguish metrics and keep core table counts. At end both environments stopped. No automated execution script is claimed to have run on Windows yet. Adapt Linux script conceptually; its virsh, SSH IP discovery, Linux PSS and disk `st_blocks` cannot be reused unchanged.

### Windows controller design / acceptance criteria

Implement `windows/scripts/run_benchmarks.py` or PowerShell equivalent with `--check` (non-measurement validation) and explicit `--run` (full test). Use Python `subprocess.run([...], capture_output=True, text=True, timeout=...)` without shell injection; Windows executable paths configurable. Separate functions `start_vm`, `stop_vm`, `start_container`, `stop_container`, `wait_ready`, `measure_memory`, `measure_disk`, `cpu_test`, `http_test`, `append_result`. Use `try/finally` to stop only dedicated workloads started by script; do not kill unrelated processes. Use bounded timeouts, save stderr, check return codes, preserve partial data with explicit incomplete status. Validate parser using real smoke output before official run. Keep original Linux script unchanged and record version/commit. Never invent benchmark output. The receiving LLM should generate the Windows controller after inspecting real tool paths, `showvminfo`, versions and the chosen memory method.

Illustrative readiness function (new design, not tested on teammate's machine):

```python
import hashlib, time, urllib.request

def wait_ready(url, expected_sha, started, timeout=180):
    # Pass started=time.monotonic() captured BEFORE the successful start CLI.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    while time.monotonic() - started < timeout:
        remaining = timeout - (time.monotonic() - started)
        if remaining <= 0:
            break
        try:
            with opener.open(url, timeout=min(1, remaining)) as response:
                if response.status == 200 and hashlib.sha256(response.read()).hexdigest() == expected_sha:
                    return time.monotonic() - started
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(0.2)
    raise TimeoutError(f"Readiness timeout: {url}")
```

In the full implementation also check the start CLI return code, include bounded start-command timeout, reject unexpected redirect/final URL, and log each attempt or final validation. Validate exact byte hash with `hashlib.sha256(Path(...).read_bytes()).hexdigest()`. The timer must not start after the CLI returns.

## 13. Windows memory and disk measurements — do not mislabel them

Linux PSS cannot be reproduced directly by reading Windows process working sets. Choose the Windows measurement plan before collecting data and keep it fixed. Original proposal's VBoxHeadless process memory vs `docker stats` may be collected as diagnostic evidence, but these accounting boundaries differ. Do not label them both PSS or compare their absolute values to Linux PSS. Recommended primary Windows memory metric: paired **incremental Windows host physical memory use** with Docker Desktop/WSL baseline warm, both benchmark workloads stopped. For each condition collect baseline and post-start stabilized readings using same sampling method, e.g. five samples spaced 1 s, median each; report delta in MiB. `Win32_OperatingSystem.FreePhysicalMemory` is reported in KiB and is a system-level estimate; caches, background processes, memory compression and retained WSL memory can affect it. Keep raw baseline and active values. Negative deltas can happen; preserve and explain them, do not clip. Report if differences are within background variability. Do not compare the delta numerically against Linux process PSS as if it were the same metric. If time permits, add a new equivalent system-level Linux experiment on the original laptop, separately labeled, not by changing the old data. This is optional, not required or completed.

PowerShell diagnostic commands (run when corresponding environment is active; record exact sampling definitions):

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object TotalVisibleMemorySize,FreePhysicalMemory
Get-Process -Name VirtualBoxVM,VBoxHeadless,VmmemWSL,Vmmem -ErrorAction SilentlyContinue | Select-Object Id,ProcessName,WorkingSet64,PrivateMemorySize64
# Verify actual process name and PID belongs to the benchmark VM.
docker stats --no-stream --format '{{json .}}' benchmark-container-win
```

For host delta use `(median baseline FreePhysicalMemory KiB - median active FreePhysicalMemory KiB)/1024`. Windows process PrivateMemorySize64 is not resident PSS; WorkingSet64 includes shared pages. `VmmemWSL` may aggregate multiple distros/services and persist after a container stops; don't attribute its full size to one container. `docker stats` is container cgroup accounting, not total WSL/Desktop overhead. Save all three as separately named diagnostics if feasible. The VM should be off during Docker readings and vice versa. Do not run WSL shutdown between paired measurements; document baseline drift. To claim system-wide footprint, account for backend baseline as well (optional separate cold stack experiment).

Disk footprint: record dynamically allocated VDI file length in bytes using the actual path from `showvminfo`; Windows NTFS allocated bytes can differ from file length if sparse/compressed. If obtaining true allocated size, document the exact supported Windows API and test it; otherwise label VDI file length. Docker reported image size + container writable-layer size is not WSL VHDX's physical footprint. Measure VHDX baseline/increment separately only if storage path and backend state can be verified. Do not compact Docker/WSL/VDI disks mid-run. No disk speed claim.

```powershell
& $VBox showvminfo "benchmark-vbox" --machinereadable
# Substitute verified actual VDI path, not a guessed path:
Get-Item '<ACTUAL_VDI_PATH>' | Select-Object FullName,Length
docker image inspect -f '{{.Size}}' vm-docker-benchmark:windows-1.0
docker inspect --size -f '{{.SizeRw}}' benchmark-container-win
```

Divide bytes by 1048576 for MiB. Store Windows primary memory as `idle_memory_host_delta`, VDI as `disk_vdi_file_length`, Docker as `disk_image_plus_rw` with clearly different method labels. If a joint within-Windows table uses metric `disk_footprint`, show exact per-environment methods and flag non-equivalence; do not merge with Linux storage footprint without a conspicuous accounting caveat. Report container/VM process diagnostic memory separately. Windows results are valid even if methods are not exactly matched to Linux, but only compatible metrics should appear as a common four-condition quantitative chart.

## 14. Windows security, isolation and portability inspection

After performance testing, start dedicated workloads solely for read-only inspection. Record actual guest Linux kernel, container kernel and WSL version; do not compare `/proc` namespace IDs across independent kernels (numeric IDs are kernel-local). If you can inspect the actual Docker engine's Linux host namespace safely using supported mechanisms, compare within that same kernel; otherwise report container namespace IDs and configuration only. Ubuntu user's WSL distro is not automatically the engine's namespace baseline. Do not assume AppArmor is enabled; WSL backend may differ. Check Windows VBS/Hyper-V status, VirtualBox VM configuration, logs, NAT, shared folders, clipboard/device settings; no attacks or escape attempts.

```powershell
wsl --version
wsl --list --verbose
docker info --format '{{json .SecurityOptions}}'
docker inspect --format 'Privileged={{.HostConfig.Privileged}} AppArmor={{.AppArmorProfile}} SecurityOpt={{json .HostConfig.SecurityOpt}} CgroupNamespace={{.HostConfig.CgroupnsMode}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' benchmark-container-win
docker exec benchmark-container-win uname -r
docker exec benchmark-container-win ls -l /proc/self/ns
docker exec benchmark-container-win sh -c 'grep -E "^(Cap|Seccomp|NoNewPrivs)" /proc/1/status'
docker exec benchmark-container-win cat /proc/1/attr/current
& $VBox showvminfo "benchmark-vbox" --machinereadable
# Through SSH or guest console: uname -r; cat /etc/os-release; lscpu
```

Record unsupported commands/errors as unavailable, not false. Keep security inspection after performance so it does not disturb measurement sequence. Qualitative analysis: VM separate guest kernel; container shares WSL Linux kernel; Docker Desktop adds VM boundary to Windows; namespaces/cgroups/capabilities/seccomp; hypervisor/kernel/runtime attack surfaces; image supply chain; portability depends on CPU architecture, kernel features, drivers, images and VM formats; VM/container use cases. Do not claim security superiority based solely on config or compare Windows NT and Linux namespace IDs. No penetration tests, migration or hardening changes needed.

## 15. Evidence, data schema and quality gates

For every Windows experiment create a separate folder; do not overwrite Linux data or previous failures:

```text
results/windows/windows-YYYYMMDD-HHMMSS/
  raw_results.csv
  methodology.json
  host-specs.txt
  wsl-version.txt
  wslconfig-sanitized.txt
  docker-version.txt
  docker-info.txt
  virtualbox-version.txt
  vbox-showvminfo.txt
  VBox.log
  preflight-vm.txt
  preflight-container.txt
  source-hashes.txt
  run-01-VirtualBox-startup.txt
  run-01-VirtualBox-memory.txt
  run-01-VirtualBox-disk.txt
  run-01-VirtualBox-cpu.txt
  run-01-VirtualBox-warmup.txt
  run-01-VirtualBox-web-c10.txt  # plus c50/c100 and DockerDesktop counterparts
  ...
  security-config.txt
  COMPLETE.txt                  # create only when all intended valid measurements exist
```

Recommended CSV schema (Linux raw schema is `run,environment,metric,concurrency,value,unit,method`; preserve it, then add provenance columns for merged analysis):

```csv
study_id,host_id,run,environment,metric,concurrency,value,unit,method
```

Use environment labels `VirtualBox` and `DockerDesktop` for W; retain `KVM` and `Docker` for L. Non-web concurrency blank or 0 consistently; don't treat blank as missing observation. `startup_time` s, `cpu_throughput` events/s, `web_throughput` requests/s, `web_mean_latency` ms, `web_p95_latency` ms match original definitions. Windows memory/disk method distinctions as above. Do not fabricate example numeric rows. Save any additional diagnostic records in a separate CSV with unique metric labels. Metadata JSON should include desktop CPU/RAM/storage, OS/build, WSL versions/backend/settings, VBox version and execution backend, Desktop/Engine versions, Nginx and Sysbench versions, hashes, image tag/digest, VM and container allocations, client executable/version/location, endpoint paths, run order, idle/cooldown durations, timeouts, power plan, commands, commit, invalid runs, metric definitions and deviations.

Validation before writing final paper:
- 5 valid readings for every intended environment/condition; unique keys including study ID; numeric finite values; startup >0; throughput >0; units consistent; p95 values allowed to be 0 if rounded.
- Check all 30 HTTP logs per testbed (5 × 2 × 3); each 5,000 complete, 0 failed, 0 reported non-2xx; correct length; 10 warmup logs; no silent skips. Preserve failed/incomplete attempts separately.
- Recalculate from raw logs wherever possible; compare extracted CSV; startup durations from timer records; check PSS vs Windows memory methods, disk labels and sample counts.
- Recompute mean, sample SD (`ddof=1`), min, max, n for each condition; do not round before computing; show mean ± SD. SD is not confidence interval; don't claim statistical significance without suitable testing. Repeated disk values are not independent image builds.
- Use `Docker change (%) = (mean_container - mean_VM) / mean_VM * 100` within each host, clearly state denominator and interpretation; VM web advantage uses container denominator, so label it differently. For latency lower is better. Do not compute percentage if denominator zero/near zero (possible host memory deltas). Use the same formulas for both testbeds. Do not average percentage changes across hosts as universal estimates.

## 16. Combined analysis, graphs and report

1. Preserve original Linux raw CSV and analysis unchanged; add `study_id=linux` and `host_id=ryzen-laptop` only to a **derived** merged table, not the raw evidence. Add Windows study/host labels to new rows. Recompute both sets from raw data rather than using pasted rounded means.
2. Produce separate Linux and Windows descriptive tables. For compatible metrics, use grouped or faceted plots by testbed with VM and container colors, n=5 and ±1 sample SD. Plot startup, CPU, web throughput vs concurrency, mean latency and p95. Show memory/disk in separate panels with explicit method labels (or qualitatively compare patterns); no misleading common PSS bar for Windows. If a four-way table includes these, provide per-cell method and avoid percentage cross-host comparison. For combined interpretation, emphasize within-host differences and similarities, not a ranking of operating systems.
3. Discuss whether Windows repeats or diverges from Linux's surprising KVM web advantage. Hypotheses: Windows port forwarding and NAT, WSL network/VM overhead, VBox Hyper-V backend, kernels, CPU scheduler, workload/client/platform differences. These are potential explanations, not demonstrated causes. Do not claim Docker Desktop is slower/faster than Docker Engine because OS changed; desktops are different hardware. A native bare-metal baseline, same-hardware dual boot, networking microbenchmarks or multiple workloads could be future work, not completed experiments.
4. Answer RQ1–RQ3 for each testbed and RQ4 with actual security inspection plus literature. State what was not measured: attack resistance, portability migration, disk I/O speed, network bandwidth, energy, GPU, database workload, horizontal scaling, production load, remote cloud infrastructure. No fabricated screenshots.
5. Recommendations conditional on actual evidence: rapid deployment, resource-constrained workloads, separate kernel/OS requirements, application performance, management/security needs. Hybrid VM+container deployments may be recommended but were not implemented. Avoid universal winner.

### Term paper requirements and structure

Faculty's exact requirements file: approximately 10–15 pages, Abstract, Introduction, Objectives, Background and literature review, Main discussion or comparative analysis, Challenges and limitations, Future trends or recommendations, Conclusion, at least 8 reliable references; LaTeX recommended. The half-update separately required a literature review of at least 9 papers; current Excel matrix has 10. The previously prepared Linux-only paper is 13 pages, 14 references and IEEE-style numbered citations in a single-column layout; use it as a draft, not the final combined report. Keep original project title and author IDs unless team corrects them. Do not claim formal IEEE conference compliance if using a single-column layout. Target 10–15 pages by consolidating plots and removing redundant prose rather than adding pages without review.

Suggested sections:

| Section | Content |
|---|---|
| Abstract | Both testbeds, protocol and actual final findings; write last |
| Introduction | Cloud virtualization, student/small-team motivation, scope |
| Objectives/RQs | Four neutral research questions |
| Background/literature | Architecture, 10+ relevant papers, defensible contribution |
| Methodology | Hardware/software table for both machines, topology diagram, resource limits, metrics, protocol and differences |
| Results | Linux results + Windows results, descriptive statistics, combined compatible-metric figures |
| Comparative discussion | Within-host results, cross-host descriptive patterns, security/isolation/portability |
| Challenges/limitations | Storage resolution, platform change, Windows coexistence issues if observed, measurement boundaries, hardware confounding |
| Future trends/recommendations | Conditional deployment advice, future controlled experiments |
| Conclusion | RQ answers with observed findings only |
| References and reproducibility | Numbered citations, repository and evidence links, verified sources |

Literature: use the supplied 10-paper workbook; check publication/DOI and actual findings. Previous sources include Felter et al. (2015), Aqasizade et al. (2024), Poudel & Kattel (2026), Hriez & Haikal (2026), Oki & Sadiq (2025), and a 2021 lightweight hypervisor study that already includes startup/Nginx tests. Do not claim "no one has compared KVM/Docker startup or web performance"; original proposal's novelty claim must be revised based on literature. Updated contribution is reproducible two-testbed case study with matched workloads and configuration evidence; not a systematic review, not a universal causal study. Verify at least eight reliable references and retain at least nine actual papers in literature update. Official docs support methodology/security and are additional to academic papers. Reuse verified bibliography if available; never invent DOI, author names or publication details. Relevant security guidance: NIST SP 800-190 (https://doi.org/10.6028/NIST.SP.800-190) and SP 800-125 (https://doi.org/10.6028/NIST.SP.800-125).

Final deliverables: updated literature workbook if needed, Windows scripts/config, raw logs and CSV, metadata, actual screenshots, graphs and statistics, combined LaTeX source ZIP + compiled PDF, final presentation, speaker notes/viva and GitHub README. Final presentation should show both architectures, actual challenges, test validation, results, trade-offs and limitations. Half-update slides are historical; do not label Windows completed before evidence.

## 17. Practical troubleshooting and screenshot list

Potential Windows problems (not yet encountered): WSL unavailable/virtualization disabled → inspect firmware and features; WSL 1 → confirm/convert with user agreement; VBox slow with Hyper-V → record backend/logs, retain WSL; port conflict → inspect listeners and choose recorded free local port; SSH timeout → NAT rule, guest SSH service, actual username/key; Docker daemon unreachable → start Desktop, verify Linux context/WSL engine; image build failure → capture package/network logs; hash mismatch → exact files/CRLF, reload Nginx and rebuild if necessary; OOM → inspect WSL global and container limits; disk full → inspect and recover only agreed safe cache, never prune volumes. Do not claim these occurred unless teammate provides evidence. If versions/settings change after failure, rerun comparable conditions, log why and retain failed evidence.

Screenshots to collect from Windows after actual implementation (not available yet): Windows specs/Task Manager, WSL version 2, Docker Desktop WSL backend and Linux containers, VirtualBox settings 2 vCPU/2 GiB and NAT rules, both web pages with localhost ports, hash equality/preflight, resource limits, benchmark completion (no fabricated terminal), security outputs. Linux implementation screenshots were not uploaded previously; ask first teammate whether local copies exist. Graphs/diagrams are generated visual evidence, not screenshots of execution. Redact unrelated personal details/tokens before publishing.

## 18. Final checklist and current status

- [x] Original proposal and literature review (10 papers)
- [x] Linux implementation and problems resolved
- [x] Linux benchmark collection (130 values) and statistics
- [x] Linux security inspection
- [x] Half-update PPTX and Bangla script/command guide
- [x] Linux-only term paper draft prepared
- [x] GitHub repository created (user reported; contents not verified)
- [ ] Teammate shares repository URL and original workload/scripts/logs
- [ ] Record desktop hardware and Windows version
- [ ] Agree Windows Docker image choice and memory/disk accounting protocol
- [ ] Install/check WSL 2, Docker Desktop, VirtualBox, client
- [ ] Create VM, Docker container and verify exact website
- [ ] Implement/test Windows automation, then run five valid repetitions per condition
- [ ] Inspect Windows security and collect screenshots
- [ ] Validate Windows raw data and produce combined descriptive analysis
- [ ] Revise final literature, LaTeX paper, slides and conclusions
- [ ] Review with both teammates and submit

## 19. Official technical references for the Windows implementation

These were checked during handover preparation; confirm installed-version options when executing. Do not use soccer-related "WSL" sources: WSL here means Windows Subsystem for Linux.

- Microsoft WSL install/basic commands: https://learn.microsoft.com/en-us/windows/wsl/basic-commands
- WSL configuration and global resource limits: https://learn.microsoft.com/en-us/windows/wsl/wsl-config
- WSL networking (NAT versus mirrored): https://learn.microsoft.com/en-us/windows/wsl/networking
- Docker Desktop Windows install: https://docs.docker.com/desktop/setup/install/windows-install/
- Docker Desktop WSL 2 backend: https://docs.docker.com/desktop/features/wsl/
- Docker Desktop settings: https://docs.docker.com/desktop/settings-and-maintenance/settings/
- Docker resource constraints: https://docs.docker.com/engine/containers/resource_constraints/
- VirtualBox downloads: https://www.virtualbox.org/wiki/Downloads
- Oracle VBox 7.2 CLI: https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/vboxmanage.html
- Oracle VirtualBox networking: https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/networkingdetails.html
- Oracle Hyper-V coexistence: https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/AdvancedTopics.html
- ApacheBench manual: https://httpd.apache.org/docs/2.4/programs/ab.html
- Apache Windows guide: https://httpd.apache.org/docs/2.4/platform/windows.html
- Docker security: https://docs.docker.com/engine/security/
- Ubuntu Server: https://ubuntu.com/download/server

## 20. Companion bundle manifest and evidence limitations

The ZIP accompanying this document includes the Markdown handover, existing original proposal, faculty requirements, literature review, half-update deck with pipeline, existing command guide and Linux-only term paper PDF, plus exact Linux raw, summary and comparison CSVs. These are existing artifacts; the bundle does not contain any newly collected Windows data. `raw_results.csv` was rechecked for 130 unique metric observations; existing summary means and sample SD were verified against it when preparing this handover. The original large raw logs archive, original security log, original Python source, original website/config and complete LaTeX source are not mounted in this handover export: fetch them from GitHub or the first teammate rather than reconstructing them and labeling them original. The GitHub repository exists according to user but was not accessed; no commit or push was performed here. Windows commands and controller design are a proposed next-stage guide and not live-tested on the teammate's desktop. All versions, errors and Windows results remain pending.

**Next action:** share this document + bundle and actual GitHub URL with your teammate. His LLM should begin with §7, not jump to report writing.
