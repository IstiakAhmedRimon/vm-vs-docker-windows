#!/bin/bash
# Run in the VM with sudo: "off" stops automatic updates for the benchmark, "on" restores them.
set -euo pipefail

conf=/etc/apt/apt.conf.d/20auto-upgrades
backup=/root/20auto-upgrades.before-benchmark

case "${1:-}" in
off)
    test -e "$backup" || cp "$conf" "$backup"
    printf 'APT::Periodic::Update-Package-Lists "0";\nAPT::Periodic::Unattended-Upgrade "0";\n' > "$conf"
    systemctl disable --now apt-daily.timer apt-daily-upgrade.timer
    ;;
on)
    test -e "$backup" && cp "$backup" "$conf"
    systemctl enable --now apt-daily.timer apt-daily-upgrade.timer
    ;;
*)
    echo "usage: sudo bash vm-updates.sh off|on"
    exit 2
    ;;
esac

echo "--- check ---"
cat "$conf"
for t in apt-daily.timer apt-daily-upgrade.timer; do
    echo "$t: enabled=$(systemctl is-enabled $t || true) active=$(systemctl is-active $t || true)"
done
echo "UPDATES ${1^^} DONE"
