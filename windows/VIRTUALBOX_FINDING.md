# Finding: VirtualBox beside WSL 2 is unstable on this PC

Status on 31 December 2026. Everything here is a diagnostic, not a benchmark result.

## Summary

With WSL 2 on, VirtualBox 7.2.24 cannot use the CPU's virtualization (VT-x) directly and runs on the Windows hypervisor instead (`NEM` in `VBox.log`). On this PC that makes the Linux VM stall under CPU load and often hang while booting. The Docker container has started normally every time so far; the pause test was run in WSL Ubuntu, not in the container.

## Setup

Windows 11 Pro build 26300, Intel i7-10700, WSL 3.0.5, Docker Desktop 4.102.0, VirtualBox 7.2.24 r175303. VM: Ubuntu 24.04.5, kernel 6.8.0-163, 2 vCPU, 2048 MiB. VBS and Memory Integrity are on and stay on.

## What was measured

| Observation | Value | Evidence (in `windows/metadata/` unless a full path is given) |
|---|---|---|
| Longest pause of a small task during sysbench | 8.9 to 9.7 s in 10 s runs | `clock-check-sysbench-20261231-111817.txt` |
| Same busy-loop test in WSL Ubuntu | 0.054 s | `stall-diagnosis.txt` |
| VM clock against Windows clock, baseline settings | worst drift 0.0269% | `clock-check-*.txt` |
| Boot hangs in the setting trials, baseline settings | 3 of 5 boots | `stall-trials/` |
| Other paravirt providers, x2APIC off | none passed | `stall-trials/summary.jsonl` |
| Third vCPU left free for timers | 6 clean boots, then boot 7 froze | `third-vcpu-test/` |
| Pilot web test, VM at 10 / 50 / 100 | 3643 / 139 / 152 requests/s, 0 failed; 60 s timer lag in `VBox.log` | `results/windows/pilot-20261231-124014/` |
| Host-side timer workaround | helped, then the VM froze on boot 4 | `kicker-test/` |

A hung boot stops at `Loading essential drivers`. One recovered after about 210 s; others were still stuck after more than 5 minutes.

## Likely cause

The symptoms match the open VirtualBox issue 1003: https://github.com/VirtualBox/virtualbox/issues/1003. VirtualBox runs all timers on the last vCPU, and on the Windows hypervisor that vCPU can stay in guest code so the timers stop. The match is strong, but the cause was not proven here by a fixed build. A second problem is separate from this. Kicker boot 4 and third-vCPU boot 7 froze at the same two kernel code addresses (after removing the kernel's random offset), with interrupts off on vCPU 0. The kicker was not running in the second case, so it did not cause this freeze. The cause is unknown.

VirtualBox 7.1.18 has the same timer code, so it was not tried.

## Decision

The user keeps the original plan: VirtualBox, WSL 2 and Docker Desktop, with baseline VM settings. No Hyper-V VM, no VirtualBox 7.1, no timer workaround. A later test with 3 configured vCPUs and 2 usable ones failed as well, so 2 vCPUs stay.

## What this means for the results

- Failed starts are counted and reported next to the startup time. The startup mean alone would make the VM look better than it is.
- Sysbench throughput uses a clock that was checked in every run, but other work in the VM may stall while it runs.
- Web results may include stalls. Slow runs are kept.
- This describes one PC and one VirtualBox version. It does not show that VirtualBox or virtual machines are unstable in general.
