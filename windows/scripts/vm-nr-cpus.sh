#!/bin/bash
# Run in the VM with sudo: "on" makes Ubuntu use at most 2 CPUs from the next boot, "off" removes that.
set -euo pipefail

conf=/etc/default/grub.d/99-benchmark-nr-cpus.cfg

case "${1:-}" in
on)
    mkdir -p /etc/default/grub.d
    echo 'GRUB_CMDLINE_LINUX="$GRUB_CMDLINE_LINUX nr_cpus=2"' > "$conf"
    ;;
off)
    rm -f "$conf"
    ;;
*)
    echo "usage: sudo bash vm-nr-cpus.sh on|off"
    exit 2
    ;;
esac

update-grub

echo "--- check ---"
if test -e "$conf"; then cat "$conf"; else echo "$conf: absent"; fi
total=$(grep -cE '^\s*linux\s' /boot/grub/grub.cfg || true)
with=$(grep -E '^\s*linux\s' /boot/grub/grub.cfg | grep -c 'nr_cpus=2' || true)
echo "kernel lines in grub.cfg: $total, with nr_cpus=2: $with"
if [ "$1" = on ]; then want=$total; else want=0; fi
if [ "$total" -gt 0 ] && [ "$with" = "$want" ]; then
    sync
    echo "NR_CPUS ${1^^} DONE"
else
    echo "NR_CPUS ${1^^} FAILED"
    exit 1
fi
