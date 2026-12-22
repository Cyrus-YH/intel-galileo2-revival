#!/bin/sh
# Read available device attributes without changing modes, mounts or services.
show_files() {
    for file in "$@"; do
        if [ -r "$file" ]; then
            printf '%s ' "$file"
            cat "$file"
        fi
    done
}

echo BOARD
date
uname -srm
show_files /sys/class/dmi/id/board_name /sys/class/dmi/id/bios_version
grep -E 'model name|cpu MHz|flags' /proc/cpuinfo
head -n 4 /proc/meminfo
show_files /proc/loadavg /proc/uptime /sys/class/thermal/thermal_zone0/temp

echo STORAGE
df -h /
show_files /sys/block/mmcblk0/size /sys/block/mmcblk0/mmcblk0p2/size /proc/mtd

echo INTERFACES
if command -v lspci >/dev/null 2>&1; then lspci; fi
for bus in i2c spi; do
    for device in /sys/bus/"$bus"/devices/*; do
        [ -d "$device" ] || continue
        show_files "$device/name" "$device/modalias"
        if [ -L "$device/driver" ]; then readlink "$device/driver"; fi
    done
done
for gpio in /sys/class/gpio/gpiochip*; do
    show_files "$gpio/label" "$gpio/ngpio"
done
for adapter in /sys/class/net/*; do
    [ -e "$adapter/device" ] || continue
    show_files "$adapter/speed" "$adapter/duplex" "$adapter/carrier" \
        "$adapter/statistics/rx_errors" "$adapter/statistics/tx_errors"
done
show_files /sys/bus/usb/devices/usb*/product /sys/class/udc/*/current_speed \
    /sys/class/pwm/pwmchip0/npwm /sys/class/rtc/rtc0/name /proc/consoles \
    /sys/bus/iio/devices/iio:device0/in_voltage0_scale \
    /sys/bus/iio/devices/iio:device0/in_voltage[0-5]_raw \
    /sys/class/thermal/thermal_zone0/temp
