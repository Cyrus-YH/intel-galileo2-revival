#!/bin/sh
# 25 snapshots, approximately two minutes. See tools/results.py thermal.
set -eu
pid=$(pidof sketch.elf) || { echo 'No sketch.elf process' >&2; exit 2; }
case "$pid" in ''|*[!0-9]*) echo 'Expected one running sketch' >&2; exit 2 ;; esac
i=0
while [ "$i" -le 24 ]; do
    read -r up rest < /proc/uptime
    read -r temp < /sys/class/thermal/thermal_zone0/temp
    read -r cpu user nice system idle io irq soft rest < /proc/stat
    ticks=$(awk '{print $14, $15}' "/proc/$pid/stat")
    switches=$(awk '/^voluntary_ctxt_switches:/{print $2}' "/proc/$pid/status")
    echo "$up $temp $user $nice $system $idle $io $irq $soft $ticks $switches"
    i=$((i + 1))
    [ "$i" -eq 25 ] || sleep 5
done
