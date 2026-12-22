#pragma once
#include <stdio.h>

// Fixed, local observations only. No command arguments are accepted over USB.
static void linuxReport() {
  const char *query =
      "export PATH=/bin:/sbin:/usr/bin:/usr/sbin; "
      "echo '[System]'; uname -a; cat /proc/uptime; "
      "for f in /etc/os-release /etc/issue /etc/version "
      "/sys/class/dmi/id/board_name /sys/class/dmi/id/bios_version; do "
      "if [ -r $f ]; then echo $f; cat $f; echo; fi; done; "
      "echo '[CPU]'; cat /proc/cpuinfo; "
      "echo '[RAM]'; head -n 16 /proc/meminfo; "
      "echo '[Storage]'; cat /proc/partitions /proc/mtd; cat /proc/mounts; df "
      "-k; "
      "echo '[Boot]'; for opt in $(cat /proc/cmdline); do case $opt in "
      "root=*|rootfstype=*|initrd=*|console=*) echo $opt;; esac; done; "
      "echo '[Processes]'; for f in /proc/[0-9]*/comm; do if [ -r $f ]; then "
      "echo $f $(cat $f); fi; done; "
      "echo '[Network]'; for n in /sys/class/net/*; do echo $n $(cat "
      "$n/operstate); done; "
      "ifconfig -a; "
      "echo '[GPIO]'; ls /sys/class/gpio; "
      "for f in /sys/class/gpio/gpiochip*; do echo $f $(cat $f/label) $(cat "
      "$f/ngpio); done; "
      "echo '[Devices]'; ls /dev/ttyGS* /dev/ttyS* /dev/i2c* /dev/spidev* "
      "/dev/mmc* /dev/gpio*; "
      "echo '[Software]'; for p in python python2 python3 ssh sshd dropbear "
      "dbclient opkg gcc g++ busybox; do "
      "found=0; for d in /bin /sbin /usr/bin /usr/sbin /usr/local/bin "
      "/usr/local/sbin; do "
      "if [ -x $d/$p ]; then echo $d/$p; found=1; fi; done; "
      "if [ $found = 0 ]; then echo $p not-found-in-standard-dirs; fi; done; "
      "ls -l /bin/sh /bin/ls; ls /usr/bin/python* /usr/local/bin/python*; "
      "echo '[Board]'; cat /sys/class/dmi/id/product_name; echo; ls "
      "/sys/block; ls /dev/ttyQRK*; "
      "echo '[Sketch]'; ls -l /sketch/; echo '[Done]'";
  Serial.println("BEGIN LINUX");
  FILE *stream = popen(query, "r");
  if (stream) {
    char buf[160];
    while (fgets(buf, sizeof(buf), stream)) {
      Serial.print(buf);
      delay(3);
    }
    int rc = pclose(stream);
    if (rc) Serial.println("ERROR SHELL");
  } else
    Serial.println("ERROR PIPE");
  Serial.println("END LINUX");
}
