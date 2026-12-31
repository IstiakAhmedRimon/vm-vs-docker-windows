#!/bin/bash
# Run in the VM with sudo: turn swap off permanently and install sysbench only.
set -euo pipefail

cp -n /etc/fstab /etc/fstab.before-swap-off
sed -i -E 's|^(/swap\.img[[:space:]].*)$|# disabled for the benchmark: \1|' /etc/fstab
swapoff -a

apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y sysbench

echo "--- check ---"
grep swap /etc/fstab
echo "active swap: [$(swapon --show --noheadings)]"
free -m
dpkg-query -W sysbench
echo "STEP A DONE"
