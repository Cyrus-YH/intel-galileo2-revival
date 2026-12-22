"""Regression tests using only local fixtures. No hardware or network required."""

import contextlib
import importlib.util
import io
import struct
import tempfile
import unittest
from pathlib import Path

from tools import remote, results
from tools.microsd import check_image

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"


def load_script(name, relative_path):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tcp = load_script("galileo_tcp", "board/performance/tcp.py")
selfcheck = load_script("galileo_selfcheck", "board/selfcheck.py")


class RecordingTests(unittest.TestCase):
    def setUp(self):
        self.pins = (SAMPLES / "hardware/pins.txt").read_text(encoding="ascii")

    def test_hardware_report(self):
        self.assertIn("GPIO 20/20", results.check_pins(self.pins))

    def test_missing_and_invalid_hardware(self):
        for old, new in (
            ("GPIO 2 010", "GPIO 2 000"),
            ("GPIO 2 010", "GPIO 2 010\nGPIO 2 010"),
            ("PWM 3 1", "PWM 3 0"),
            ("512125", "0"),
            ("off=0", "off=1"),
            ("ADC 0 ", "ADC 0 4096 "),
            ("match=1", "match=0"),
            ("DONE G2", ""),
        ):
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                results.check_pins(self.pins.replace(old, new))

    def test_fan_phase_boundaries(self):
        record = results.fan_summary(SAMPLES / "performance/fan.csv")
        self.assertEqual(record["samples"], 180)
        self.assertAlmostEqual(record["seconds"], 900, delta=0.1)
        self.assertEqual((record["minimum"], record["maximum"]), (46, 46))
        self.assertAlmostEqual(record["first_minute"], 9.1277, places=4)
        self.assertAlmostEqual(record["last_minute"], 9.1281, places=4)

    def test_bad_fan_csv(self):
        data = (SAMPLES / "performance/fan.csv").read_text(encoding="ascii")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.csv"
            for damaged in ("\n".join(data.splitlines()[:-1]),
                            data.replace(",load,", ",idle,", 1),
                            data.replace(",load,46,", ",load,nan,", 1),
                            data.replace("5.003,idle", "0,idle", 1)):
                path.write_text(damaged, encoding="ascii")
                with self.assertRaises(ValueError):
                    results.fan_summary(path)

    def test_short_benchmarks(self):
        metrics = results.quick_benchmarks(SAMPLES / "performance")
        self.assertEqual(metrics["uint_Miter_s"], 49.031)
        self.assertEqual(metrics["double_Miter_s"], 11.225)
        self.assertAlmostEqual(metrics["receive_Mbps"], 94.68, places=2)
        self.assertAlmostEqual(metrics["send_Mbps"], 94.65, places=2)
        self.assertAlmostEqual(metrics["read_MiB_s"], 20.80, places=2)

    def test_cpu_and_service_samples(self):
        before = results.thermal_summary(SAMPLES / "thermal/before.txt")
        after = results.thermal_summary(SAMPLES / "thermal/after.txt")
        self.assertAlmostEqual(before["sketch_cpu"], 7.00, places=2)
        self.assertAlmostEqual(after["sketch_cpu"], 0.57, places=2)
        changed = results.thermal_summary(SAMPLES / "services/after.txt", services=True)
        self.assertAlmostEqual(changed["free_buffers_cached_mib"], 205.46, places=2)

    def test_storage_uses_anonymous_file(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as output:
            selfcheck.test_storage(Path(tmp))
            self.assertEqual(list(Path(tmp).iterdir()), [])
            digest = output.getvalue().split()[-1]
            self.assertIn(digest, (SAMPLES / "hardware/memory-sd.txt").read_text())


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.mbr = bytearray(512)
        self.mbr[510:] = b"\x55\xaa"
        self.mbr[466] = 0x83
        struct.pack_into("<II", self.mbr, 454, 2048, 104448)
        struct.pack_into("<II", self.mbr, 470, 106496, 3446784)
        self.sb = bytearray(1024)
        self.sb[56:58] = b"\x53\xef"
        for index, value in ((4, 430736), (24, 2), (92, 60), (96, 2)):
            struct.pack_into("<I", self.sb, index, value)

    def test_reference_lengths(self):
        self.assertEqual(check_image.FACTORY_SIZE, 1819280384)
        self.assertEqual(check_image.CARD * 512, 31927042048)
        self.assertEqual(check_image.END * 512, 31925993472)

    def test_original_and_expanded(self):
        count = check_image.check_mbr(self.mbr)
        self.assertEqual(check_image.check_ext(self.sb, count), 430736)
        struct.pack_into("<I", self.mbr, 474, 62248960)
        struct.pack_into("<I", self.sb, 4, 7781120)
        count = check_image.check_mbr(self.mbr)
        self.assertEqual(check_image.check_ext(self.sb, count), 7781120)

    def test_rejects_mismatching_mbr(self):
        for field in (454, 466, 470, 474, 478, 511):
            bad = self.mbr.copy()
            bad[field] ^= 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_image.check_mbr(bad)

    def test_rejects_bad_superblock_and_pending_recovery(self):
        for offset, value in ((56, 0), (24, 1), (92, 0), (96, 6), (4, 0xFFFFFFFF)):
            broken = self.sb.copy()
            struct.pack_into("<I", broken, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                check_image.check_ext(broken, check_image.OLD)

    def test_rejects_directories_and_truncated_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "sample.img"
            file.write_bytes(self.mbr)
            for path in (Path(tmp), file):
                with self.assertRaises(ValueError):
                    check_image.inspect(path)
            self.assertEqual(file.read_bytes(), self.mbr)


class ShortReads:
    """Socket substitute which returns at most 17 bytes per call."""

    def __init__(self, incoming):
        self.incoming = io.BytesIO(incoming)
        self.sent = bytearray()

    def settimeout(self, value):
        pass

    def sendall(self, data):
        self.sent.extend(data)

    def recv(self, n):
        return self.incoming.read(min(n, 17))

    def recv_into(self, target, n):
        chunk = self.recv(n)
        target[:len(chunk)] = chunk
        return len(chunk)


class TransportTests(unittest.TestCase):
    def test_short_reads_and_final_partial_block(self):
        size = 65539
        peer = ShortReads(b"x" * size + b"K")
        tcp.exchange(peer, size)
        self.assertEqual(len(peer.sent), size + 1)
        self.assertEqual(peer.sent[0], ord("K"))
        client = ShortReads(b"K" + b"x" * size)
        rates = remote.transfer(client, size)
        self.assertEqual(client.sent, b"x" * size + b"K")
        self.assertTrue(all(rate > 0 for rate in rates))

    def test_dropped_connection_is_an_error(self):
        with self.assertRaises(ConnectionError):
            tcp.exchange(ShortReads(b"x"), 2)
        with self.assertRaises(ConnectionError):
            remote.transfer(ShortReads(b"K"), 100)
        with self.assertRaises(ConnectionError):
            remote.transfer(ShortReads(b"n"), 100)

    def test_host_identity_required(self):
        address = str(remote.NETWORKS[0][1])
        options = remote.ssh_command(address, "xuser")
        self.assertIn("StrictHostKeyChecking=yes", options)
        self.assertIn("ForwardAgent=no", options)
        self.assertIn("UserKnownHostsFile=.local/known_hosts", options)
        for host, user in (("203.0.113.4", "xuser"), (address, "-o"), ("bad", "xuser")):
            with self.assertRaises(ValueError):
                remote.ssh_command(host, user)

    def test_self_contained_remote_sources(self):
        for name in ("cpu", "fan"):
            source = remote.c_source(name)
            self.assertNotIn(b'#include "common.h"', source)
            self.assertIn(b"static int temperature(void)", source)
            self.assertIn(b"int main(void)", source)


if __name__ == "__main__":
    unittest.main()
