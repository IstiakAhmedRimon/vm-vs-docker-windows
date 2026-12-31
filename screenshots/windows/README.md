# Windows screenshots

Real window captures from 31 December 2026 (UTC+6), not edited. Not a benchmark: no value here is a result.
Terminal images show commands run by a small capture script. It prints each command, then its real output, and sets the window title.
The browser used an empty temporary profile. Only one environment was running at a time.

| File | What it shows | Time |
|---|---|---|
| `01-pc-windows-wsl-docker.png` | CPU, RAM, disks, Windows build 26300.10253, WSL, Docker and VirtualBox versions | 15:53:47 |
| `02a-docker-containers-list.png` | Docker Desktop, the container list with the benchmark container running | 15:55:27 |
| `02b-docker-container-stats.png` | Docker Desktop, `benchmark-container-win` Running, memory limit 2 GB. The CPU limit is not shown on this page, see `05a` | 15:56:06 |
| `03a-virtualbox-manager.png` | VirtualBox Manager, `benchmark-vbox` Running, 2048 MB, 2 processors, NAT adapter | 15:57:05 |
| `03b-virtualbox-settings-nat.png` | VM settings and both NAT port forwards from `VBoxManage` | 15:56:38 |
| `04a-web-page-docker-8080.png` | Web page from the container, 127.0.0.1:8080 | 15:53:56 |
| `04b-web-page-vm-8081.png` | Web page from the VM, 127.0.0.1:8081 | 15:56:35 |
| `05a-docker-hashes-versions.png` | Container: page and config hashes, Nginx and Sysbench versions, limits (2 CPUs, 2 GiB, no extra swap) | 15:53:59 |
| `05b-vm-hashes-versions.png` | VM: page and config hashes, Nginx and Sysbench versions, 2 CPUs, swap 0 | 15:56:37 |
| `08a-vm-boot-hang.png` | VM screen stuck at `Loading essential drivers`. Unchanged copy of `windows/metadata/stopped-run-20261231-150912/boot-hang.png` | 15:25:05 |
| `08b-timer-lag-log.png` | Saved `VBox.log` lines: fallback to NEM, 134 s timer lag. The log is from the 15:27 start, not from the hang in `08a` | 15:53:49 |

## Missing

Numbers 06 (sysbench and ab logs from the official run) and 07 (official status, failed starts, results table) do not exist, because the official run had not been done when these were taken.
