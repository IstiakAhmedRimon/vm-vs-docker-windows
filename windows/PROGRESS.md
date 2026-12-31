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
3. VM disk location: SSD (C:, tight on space) or HDD (D:, slower, could affect startup time).
4. WSL global CPU/memory budget, and the memory/disk measurement methods.

### Do not touch

Docker already holds 18 images, 186 volumes (18.24 GB) and 21.2 GB of build cache from other work. Never prune volumes.

## Order change (31 December 2026)

The user chose to finish the Docker part before the VM. VirtualBox and `ab.exe` are not installed, and no install was started. Phase 1 is therefore only partly done: Docker, WSL, Python and Git are verified; VirtualBox and `ab.exe` are deferred.

## Phase 2: Docker setup (31 December 2026)

Status: **all Docker gate checks pass, waiting for user OK.** No official measurement has been made.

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

`benchmark-container-win` was left running after the check. It must be stopped before any VM measurement.
