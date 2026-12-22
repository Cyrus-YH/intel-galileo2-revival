#!/bin/sh
# Read counters only. No services are changed.
set -eu
i=0
while [ "$i" -le 9 ]; do
    read -r up rest < /proc/uptime
    read -r temp < /sys/class/thermal/thermal_zone0/temp
    read -r cpu user nice system idle io irq soft rest < /proc/stat
    mem=$(awk '/^(MemFree|Buffers|Cached):/{s+=$2}END{print s}' /proc/meminfo)
    echo "sample $up $temp $user $nice $system $idle $io $irq $soft $mem"
    i=$((i + 1))
    [ "$i" -eq 10 ] || sleep 5
done
