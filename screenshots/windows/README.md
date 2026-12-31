# Windows screenshots

Real window captures from 31 December 2026 (UTC+6), not edited.
Images 01 to 05 and 08 are not a benchmark: no value in them is a result. Images 06 and 07 show the official run `windows-20261231-160907` only.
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

## Official run `windows-20261231-160907`

`07a` is the window of the run itself. `06a` to `06e`, `07b` and `07c` were taken after the run and show its saved files (`windows/scripts/screenshot_official.ps1`). Nothing was run again.

| File | What it shows | Time |
|---|---|---|
| `06a-official-vm-sysbench-round2.png` | VM sysbench log, round 2. A stalled run: 623.57 events/s, uneven threads | 17:32:07 |
| `06b-official-docker-sysbench-round2.png` | Container sysbench log, round 2 | 17:32:10 |
| `06c-official-sysbench-all-rounds.png` | Events per second and per-thread events of all 10 sysbench logs. The VM stalled in rounds 2, 4 and 5 | 17:32:13 |
| `06d-official-vm-ab-c50-round2.png` | VM ApacheBench log, 50 clients, round 2: 5000 complete, 0 failed, half of the requests took 509 ms or more | 17:32:16 |
| `06e-official-docker-ab-c50-round2.png` | Container ApacheBench log, 50 clients, round 2 | 17:32:19 |
| `07a-official-run-window-20261231-160234.png` | The end of the official run: FINISHED, failure rates, summary | 16:57:07 |
| `07b-official-status-failed-starts.png` | `COMPLETE.txt` and all 17 starts: VM 7 of 12 failed, Docker 0 of 5 | 17:32:21 |
| `07c-official-results-table.png` | All 5 values, mean, sample SD, min and max. Read from the validation output, which was recalculated from the raw logs | 17:32:58 |
| `07d-official-vm-failed-start-3.png` | VM screen at failed start 3. Unchanged copy of `run-03-VirtualBox-start03-screen.png` | 16:20:39 |

All images were opened and checked: readable, no email, password or private tab. `04a` and `04b` show both students' names and IDs, because they are part of the web page.
