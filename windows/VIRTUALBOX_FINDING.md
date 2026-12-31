# Finding: VirtualBox beside WSL 2 is unstable on this PC

Status on 31 December 2026. The numbers here are diagnostics or pilot values, except in the section "Official run".

## Summary

With WSL 2 on, VirtualBox 7.2.24 cannot use the CPU's virtualization (VT-x) directly and runs on the Windows hypervisor instead (`NEM` in `VBox.log`). On this PC the Linux VM then has two separate problems: a timer stall and an early boot freeze. No fix that was tried passed. The Docker container has started normally every time so far.

## Setup

Windows 11 Pro build 26300, Intel i7-10700, WSL 3.0.5, Docker Desktop 4.102.0, VirtualBox 7.2.24 r175303. VM: Ubuntu 24.04.5, kernel 6.8.0-163, 2 vCPU, 2048 MiB. VBS and Memory Integrity are on and stay on.

## Problem 1: timer stall

When a program keeps the VM's CPU busy, timers mostly stop and other work in the VM waits. During boot the same thing can leave the VM stuck at `Loading essential drivers`.

| Observation | Value | Evidence (in `windows/metadata/` unless a full path is given) |
|---|---|---|
| Longest pause of a small task during sysbench | 8.9 to 9.7 s in 10 s runs | `clock-check-sysbench-20261231-111817.txt` |
| Same busy-loop test in WSL Ubuntu | 0.054 s | `stall-diagnosis.txt` |
| VM clock against Windows clock | worst drift 0.0269%, so the clock itself is good | `clock-check-*.txt` |
| Stuck boots | one recovered after about 210 s, others still stuck after 5 minutes | `stall-trials/` |
| Sysbench in pilot 2 | one of two threads did all 6224 events, the other 0 | `results/windows/pilot-20261231-131719/` |
| VM web speed at 10 / 50 / 100, pilot 1 | 3643 / 139 / 152 requests/s | `results/windows/pilot-20261231-124014/` |
| VM web speed at 10 / 50 / 100, pilot 2 | 3816 / 141 / 155 requests/s | `results/windows/pilot-20261231-131719/` |

Likely cause: the open VirtualBox issue 1003, https://github.com/VirtualBox/virtualbox/issues/1003. VirtualBox runs all timers on the last vCPU, and on the Windows hypervisor that vCPU can stay in guest code. The match is strong, and attaching the timer kicker released a stuck boot in 5.4 s, but there is no fixed build here to prove it. The slow web runs and the idle sysbench thread probably come from this problem too; that was not tested.

## Problem 2: early boot freeze

Cause unknown. The VM stops for good around the end of boot, and clean shutdown has no effect. Seen twice:

- **Timer kicker, boot 4:** the page was served once, then the VM froze.
- **Third vCPU, boot 7:** services were starting, the page never came, and the screen stayed the same for about 4 minutes.

In both cases vCPU 0 stood at one address with interrupts off, and both vCPUs were at the same kernel code addresses after removing the kernel's random offset. The kicker was not running the second time, so it is not the cause. It has not been seen in a baseline boot so far.

## Every fix tried

A boot counts as hung when the page or SSH did not come in time or the VM froze.

| Setting | Boots | Good | Hung or frozen | Longest pause under load | Result |
|---|---|---|---|---|---|
| Baseline (2 vCPU, paravirt `default`, x2APIC on) | 13 | 8 | 5, problem 1 | 9.7 s | kept, unstable |
| Paravirt `hyperv` | 2 | 0 | 2, problem 1 | not reached | FAIL |
| Paravirt `none` | 2 | 0 | 2, problem 1 | not reached | FAIL |
| Paravirt `legacy` (same as `none` here) | 1 | 0 | 1, problem 1 | not reached | FAIL |
| Paravirt `minimal` | 2 | 1 | 1, problem 1 | 10.036 s, drift 11.78% | FAIL |
| x2APIC off | 1 | 1 | 0 | 9.987 s | FAIL |
| Timer kicker on Windows, baseline VM | 4 | 3 | 1, problem 2 | not reached | FAIL |
| 3 vCPUs, 2 usable (`nr_cpus=2`) | 7 | 6 | 1, problem 2 | not reached | FAIL |

- **Baseline count:** the 13 boots recorded from 11:22 to pilot 2: setting trials 5 (3 hung), two boots where the first kicker version never attached (1 hung), script check, pilot 1, a start from the VirtualBox window (hung), the boot before the vCPU change, final check, pilot 2. Boots before 11:22 were not counted systematically.
- One more good boot had 2 vCPUs with `nr_cpus=2` still set, between the test and its removal. It is not in the table.
- The counts are small and were not collected under one fixed procedure, so they do not rank the settings. The official run logs its own failure rate.
- **Not tried:** VirtualBox 7.1.18 has the same timer code. A CPU affinity workaround would leave the VM with one usable CPU. A Hyper-V VM would change the study.

Evidence: `stall-trials/`, `kicker-test/`, `third-vcpu-test/`, `final-baseline/`, `forced-poweroffs.txt`.

### Later baseline boots (31 December 2026, after pilot 2)

Diagnostic counts only. They are not in the table above and are **separate from the official data**.

| Start | Boots | Good | Hung | Evidence |
|---|---|---|---|---|
| Stopped run, not official, 13:41 (before the Windows update) | 2 | 2 | 0 | `results/windows/windows-20261231-134153/` |
| Script check, 14:53 | 2 | 1 | 1 | `results/windows/check-20261231-145309/` |
| Stopped run, not official, 15:09 | 1 | 0 | 1, forced off | `stopped-run-20261231-150912/` |
| Check after the forced power-off, 15:27 | 1 | 0 | 1, 134 s timer lag, then clean shutdown | `stopped-run-20261231-150912/` |
| Verification start 1 of at most 3, 15:43 | 1 | 1 | 0 | `vm-verify-20261231/` |
| Stopped run, not official, 15:44 | 2 | 1 | 1, then clean shutdown | `results/windows/windows-20261231-154401/` |
| Start for screenshots, 15:56 | 1 | 1 | 0 | `screenshot-session-20261231/` |
| **Total** | **10** | **6** | **4** | |

- The last six rows are after the update to build 26300.10253: 8 boots, 4 good, 4 hung. Before it, the baseline had 15 boots, 10 good, 5 hung. The counts are too small to say that the update changed anything.
- The hung boots at 14:53 and 15:09 stood at `Loading essential drivers` (problem 1). No screenshot was taken at 15:27.
- One VM start of the 13:41 run was interrupted by Ctrl+C and is not counted.

One more diagnostic start for the security inspection at 17:31, after the official run, was good. It is not in the table.

## Official run (`windows-20261231-160907`)

| | VM | Docker |
|---|---|---|
| Starts | 12 | 5 |
| Failed | 7 (58.3%) | 0 |
| Forced off | 2 | 0 |
| Stalled sysbench runs | 3 of 5 | 0 of 5 |
| Stalled web runs at 50 and 100 | 10 of 10 | 0 of 10 |

- All 7 failed starts stopped at `Loading essential drivers` (problem 1). They came in two groups: starts 3 to 6 and starts 8 to 10. Problem 2 did not appear.
- Sysbench without a stall gave 1243.50 and 1249.62 events/s, with a stall 623.57 to 682.21.
- At 50 and 100 clients the median request took 509 to 522 ms. At 10 clients it took 2 to 3 ms.
- No request failed and all 5 VM trials are valid by the fixed rules.

## Decision

The user keeps the original plan with final settings: VirtualBox 7.2.24, WSL 2, Docker Desktop, 2 vCPUs, no `nr_cpus`, no kicker.

## What this means for the results

- Failed starts are counted and reported next to the startup time. The startup mean alone would make the VM look better than it is.
- **VM sysbench can vary a lot.** The two pilots gave 1214.68 and 622.24 events/s, both valid by the rules. The per-thread line in each raw log shows whether one thread was blocked. Report the spread, not only the mean.
- Web results may include stalls. Slow runs are kept.
- This describes one PC and one VirtualBox version. It does not show that VirtualBox or virtual machines are unstable in general.
