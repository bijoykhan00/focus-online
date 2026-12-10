"""Tests for tools/snmp_sanitiser.py. All capture lines are synthetic.

Run from the repository root:
    python3 -m unittest discover -s tools/tests -v
"""
from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import snmp_sanitiser as s  # noqa: E402

KEY = b"k" * 32

# Synthetic BDCOM-style captures (formats follow net-snmp `snmpwalk -On` output).
BDCOM_MAC = (
    ".1.3.6.1.4.1.3320.101.10.1.1.3.12 = Hex-STRING: 00 1A 2B 3C 4D 5E \n"
    ".1.3.6.1.4.1.3320.101.10.1.1.3.13 = Hex-STRING: 00 1A 2B 3C 4D 5F \n"
)
BDCOM_RX = (
    ".1.3.6.1.4.1.3320.101.10.5.1.5.12 = INTEGER: -215\n"
    ".1.3.6.1.4.1.3320.101.10.5.1.5.13 = INTEGER: -65535\n"
)
IF_DESCR = (
    '.1.3.6.1.2.1.2.2.1.2.12 = STRING: "EPON0/4:43"\n'
    '.1.3.6.1.2.1.2.2.1.2.1 = STRING: "GigaEthernet0/1"\n'
)
SYS_DESCR = (
    '.1.3.6.1.2.1.1.1.0 = STRING: "BDCOM(tm) P3310C Software, Version 10.1.0F Build 00000\n'
    'Copyright by Example Test, base MAC 00:1a:2b:00:00:01"\n'
)
FDB = ".1.3.6.1.2.1.17.4.3.1.1.0.26.43.60.77.94 = Hex-STRING: 00 1A 2B 3C 4D 5E \n"


def sanitise(text: str, mapper: s.Mapper = None):
    mapper = mapper or s.Mapper(KEY)
    sanitiser = s.CaptureSanitiser(mapper)
    stats = s.FileStats()
    return sanitiser.sanitise(text, stats), stats, sanitiser


def hex_bytes(line: str) -> bytes:
    return bytes(int(t, 16) for t in re.findall(r"[0-9A-F]{2}", line.split("Hex-STRING:")[1]))


class MacTests(unittest.TestCase):
    def test_hex_mac_keeps_oui_changes_nic_and_layout(self):
        out, stats, _ = sanitise(BDCOM_MAC)
        lines = out.split("\n")
        first = hex_bytes(lines[0])
        self.assertEqual(first[:3], bytes.fromhex("001A2B"))
        self.assertNotEqual(first, bytes.fromhex("001A2B3C4D5E"))
        self.assertTrue(lines[0].startswith(".1.3.6.1.4.1.3320.101.10.1.1.3.12 = Hex-STRING: "))
        self.assertTrue(lines[0].endswith(" "))
        self.assertNotEqual(hex_bytes(lines[0]), hex_bytes(lines[1]))
        self.assertEqual(stats.counts["mac"], 2)

    def test_scramble_oui_replaces_vendor_part(self):
        out, _, _ = sanitise(BDCOM_MAC, s.Mapper(KEY, scramble_oui=True))
        fake = hex_bytes(out.split("\n")[0])
        self.assertNotEqual(fake[:3], bytes.fromhex("001A2B"))
        self.assertEqual(fake[0] & 0x03, 0x02)  # locally administered, unicast

    def test_same_mac_maps_consistently_across_files_and_fdb_index(self):
        mapper = s.Mapper(KEY)
        out_mac, _, _ = sanitise(BDCOM_MAC, mapper)
        out_fdb, stats, _ = sanitise(FDB, mapper)
        fake = hex_bytes(out_mac.split("\n")[0])
        oid, value = out_fdb.split(" = ")
        self.assertEqual(hex_bytes(" = " + value), fake)
        self.assertEqual(oid.split(".")[-6:], [str(b) for b in fake])
        self.assertTrue(oid.startswith(".1.3.6.1.2.1.17.4.3.1.1.0."))
        self.assertEqual(stats.counts["mac_in_oid"], 1)

    def test_string_mac_formats_are_preserved(self):
        mapper = s.Mapper(KEY)
        text = (
            ".1.1.1 = STRING: 0:1a:2b:c:d:e\n"
            '.1.1.2 = STRING: "00-1A-2B-0C-0D-0E"\n'
            '.1.1.3 = STRING: "001a.2b0c.0d0e"\n'
        )
        out, stats, _ = sanitise(text, mapper)
        a, b, c = out.split("\n")[:3]
        self.assertRegex(a, r"^\.1\.1\.1 = STRING: 0:1a:2b(:[0-9a-f]{1,2}){3}$")
        self.assertRegex(b, r'^\.1\.1\.2 = STRING: "00-1A-2B(-[0-9A-F]{2}){3}"$')
        self.assertRegex(c, r'^\.1\.1\.3 = STRING: "001a\.2b[0-9a-f]{2}\.[0-9a-f]{4}"$')
        fake = mapper.macs[bytes.fromhex("001a2b0c0d0e")]
        self.assertEqual(b.split('"')[1].replace("-", "").lower(), fake.hex())
        self.assertEqual(stats.counts["mac"], 3)

    def test_sysdescr_text_kept_but_embedded_mac_replaced(self):
        out, _, _ = sanitise(SYS_DESCR)
        self.assertIn("BDCOM(tm) P3310C Software, Version 10.1.0F Build 00000\n", out)
        self.assertNotIn("00:1a:2b:00:00:01", out)
        self.assertIn("base MAC 00:1a:2b:", out)

    def test_many_macs_with_same_oui_stay_unique_and_never_equal_a_real_one(self):
        originals = [bytes.fromhex("001a2b") + i.to_bytes(3, "big") for i in range(1, 5001)]
        mapper = s.Mapper(KEY, avoid_macs=set(originals))
        fakes = [mapper.mac(m) for m in originals]
        self.assertEqual(len(set(fakes)), 5000)
        self.assertTrue(all(f[:3] == bytes.fromhex("001a2b") for f in fakes))
        self.assertFalse(set(fakes) & set(originals))

    def test_zero_and_broadcast_macs_are_kept(self):
        text = (
            ".1.1.1 = Hex-STRING: 00 00 00 00 00 00 \n"
            ".1.1.2 = Hex-STRING: FF FF FF FF FF FF \n"
        )
        out, _, _ = sanitise(text)
        self.assertEqual(out, text)


class SerialTests(unittest.TestCase):
    def test_huawei_hex_serial_keeps_vendor_id(self):
        text = ".1.3.6.1.4.1.2011.6.128.1.1.2.43.1.3.4194304000.1 = Hex-STRING: 48 57 54 43 A1 B2 C3 D4 \n"
        out, stats, _ = sanitise(text)
        fake = hex_bytes(out.split("\n")[0])
        self.assertEqual(fake[:4], b"HWTC")
        self.assertNotEqual(fake[4:], bytes.fromhex("A1B2C3D4"))
        self.assertEqual(stats.counts["serial"], 1)

    def test_string_serial_forms_share_the_mapping(self):
        mapper = s.Mapper(KEY)
        text = (
            '.1.1.1 = STRING: "HWTCA1B2C3D4"\n'
            '.1.1.2 = STRING: "48575443A1B2C3D4"\n'
            ".1.1.3 = Hex-STRING: 48 57 54 43 A1 B2 C3 D4 \n"
        )
        out, _, _ = sanitise(text, mapper)
        a, b, c = out.split("\n")[:3]
        tail = mapper.serials[b"HWTC" + bytes.fromhex("A1B2C3D4")][4:].hex().upper()
        self.assertEqual(a, f'.1.1.1 = STRING: "HWTC{tail}"')
        self.assertEqual(b, f'.1.1.2 = STRING: "48575443{tail}"')
        self.assertEqual(hex_bytes(c)[4:].hex().upper(), tail)


class ValueTests(unittest.TestCase):
    def test_numbers_interfaces_and_messages_are_unchanged(self):
        text = (
            BDCOM_RX
            + IF_DESCR
            + ".1.3.6.1.4.1.37950.1.1.5.12.2.1.8.1.7 = No Such Object available on this agent at this OID\n"
            + ".1.2.3 = Gauge32: 1200\n"
            + ".1.2.4 = Timeticks: (12345) 0:02:03.45\n"
            + ".1.2.5 = INTEGER: registered(1)\n"
            + '.1.2.6 = ""\n'
        )
        out, stats, _ = sanitise(text)
        self.assertEqual(out, text)
        self.assertEqual(stats.counts["redacted"], 0)

    def test_vsol_power_string_is_kept(self):
        text = '.1.3.6.1.4.1.37950.1.1.5.12.2.1.8.1.7.1.1 = STRING: "0.03 mW (-14.60 dBm)"\n'
        out, _, _ = sanitise(text)
        self.assertEqual(out, text)

    def test_free_text_is_redacted_consistently_with_shapes(self):
        text = (
            '.1.1.1 = STRING: "Synthetic Client House 12"\n'
            '.1.1.2 = STRING: "Synthetic Client House 12"\n'
            '.1.1.3 = STRING: "Another Synthetic Name"\n'
        )
        out, stats, _ = sanitise(text)
        values = re.findall(r'"([^"]*)"', out)
        self.assertTrue(all(v.startswith("REDACTED-") for v in values))
        self.assertEqual(values[0], values[1])
        self.assertNotEqual(values[0], values[2])
        self.assertNotIn("Synthetic", out)
        self.assertEqual(stats.shapes["A A A 9"], 2)

    def test_phone_and_id_numbers_are_never_kept(self):
        text = (
            '.1.1.1 = STRING: "01700000000"\n'
            '.1.1.2 = STRING: "+8801700000000"\n'
            '.1.1.3 = STRING: "1234567890123"\n'
            '.1.1.4 = STRING: "ONU01700000000"\n'
        )
        out, stats, _ = sanitise(text)
        self.assertNotIn("1700000000", out)
        self.assertNotIn("1234567890123", out)
        self.assertEqual(stats.counts["redacted"], 4)

    def test_bangla_text_in_hex_string_is_redacted(self):
        data = "পরীক্ষা গ্রাহক".encode("utf-8")
        text = ".1.1.1 = Hex-STRING: " + " ".join(f"{b:02X}" for b in data) + " \n"
        out, stats, _ = sanitise(text)
        decoded = hex_bytes(out.split("\n")[0]).decode("ascii")
        self.assertTrue(decoded.startswith("REDACTED-"))
        self.assertEqual(stats.counts["redacted"], 1)
        self.assertEqual(stats.shapes["U U"], 1)

    def test_date_and_time_and_filler_hex_are_kept(self):
        text = (
            ".1.3.6.1.4.1.2011.6.128.1.1.2.46.1.22.1.1 = Hex-STRING: 07 EA 0C 0B 0A 1E 00 00 \n"
            ".1.3.6.1.4.1.2011.6.128.1.1.2.46.1.22.1.2 = Hex-STRING: 07 EA 0C 0B 0A 1E 00 00 2B 06 00 \n"
            ".1.3.6.1.4.1.2011.6.128.1.1.2.46.1.22.1.3 = Hex-STRING: 00 00 00 00 00 00 00 00 \n"
        )
        out, _, _ = sanitise(text)
        self.assertEqual(out, text)

    def test_wrapped_binary_hex_keeps_layout_and_changes_bytes(self):
        text = (
            ".1.1.1 = Hex-STRING: 01 02 03 04 05 06 07 08 09 0A 0B 0C 0D 0E 0F 90 \n"
            "91 92 93 94 \n"
            ".1.1.2 = INTEGER: 3\n"
        )
        out, stats, _ = sanitise(text)
        lines = out.split("\n")
        self.assertEqual(len(lines), len(text.split("\n")))
        self.assertRegex(lines[1], r"^([0-9A-F]{2} ){4}$")
        self.assertEqual(lines[2], ".1.1.2 = INTEGER: 3")
        self.assertNotEqual(lines[0], text.split("\n")[0])
        self.assertEqual(stats.counts["binary"], 1)

    def test_ip_addresses_are_faked_in_benchmark_range(self):
        text = ".1.1.1 = IpAddress: 10.20.30.40\nTimeout: No Response from 10.20.30.41\n"
        out, stats, _ = sanitise(text)
        self.assertNotIn("10.20.30.4", out)
        ips = re.findall(r"\d+\.\d+\.\d+\.\d+", out.split(" = ", 1)[1])
        self.assertEqual(len(ips), 2)
        for ip in ips:
            a, b = (int(x) for x in ip.split(".")[:2])
            self.assertEqual(a, 198)
            self.assertIn(b, (18, 19))
        self.assertIn("Timeout: No Response from 198.", out)
        self.assertEqual(stats.counts["ip"], 2)

    def test_unknown_loose_lines_are_removed(self):
        out, stats, _ = sanitise("Synthetic stray note\n.1.1.1 = INTEGER: 1\n")
        self.assertEqual(out, s.REMOVED_LINE + "\n.1.1.1 = INTEGER: 1\n")
        self.assertEqual(stats.counts["loose_removed"], 1)

    def test_crlf_input_keeps_crlf(self):
        out, _, _ = sanitise(BDCOM_RX.replace("\n", "\r\n"))
        self.assertEqual(out, BDCOM_RX.replace("\n", "\r\n"))

    def test_same_key_is_deterministic(self):
        text = BDCOM_MAC + '.1.1.1 = STRING: "Synthetic Client"\n'
        self.assertEqual(sanitise(text)[0], sanitise(text)[0])


class LeakCheckTests(unittest.TestCase):
    def test_clean_output_passes(self):
        out, _, sanitiser = sanitise(BDCOM_MAC + FDB + SYS_DESCR)
        errors, _ = sanitiser.find_leaks({"x/a.txt": out})
        self.assertEqual(errors, [])

    def test_original_values_left_in_output_are_reported(self):
        out, _, sanitiser = sanitise(
            BDCOM_MAC + ".1.1.1 = IpAddress: 10.20.30.40\n" + '.1.1.2 = STRING: "HWTCA1B2C3D4"\n'
        )
        tampered = out + "\n00:1a:2b:3c:4d:5e 10.20.30.40 HWTCA1B2C3D4\n"
        errors, _ = sanitiser.find_leaks({"x/a.txt": tampered})
        joined = "\n".join(errors)
        self.assertIn("original MAC", joined)
        self.assertIn("original IP address", joined)
        self.assertIn("original serial", joined)
        self.assertNotIn("3c:4d:5e", joined)  # errors never print the value


class CliTests(unittest.TestCase):
    def test_end_to_end_writes_files_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw" / "Test-Olt"
            raw.mkdir(parents=True)
            (raw / "onu-mac.txt").write_text(BDCOM_MAC, encoding="utf-8")
            (raw / "ifDescr.txt").write_text(IF_DESCR, encoding="utf-8")
            (raw / "desc.txt").write_text('.1.1.1 = STRING: "Synthetic Client"\n', encoding="utf-8")
            out_root = Path(tmp) / "out"
            code = s.main(["--input", str(Path(tmp) / "raw"), "--output", str(out_root)])
            self.assertEqual(code, 0)
            target = out_root / "Test-Olt"
            self.assertEqual(
                sorted(p.name for p in target.iterdir()),
                sorted(["onu-mac.txt", "ifDescr.txt", "desc.txt", s.REPORT_NAME]),
            )
            self.assertEqual((target / "ifDescr.txt").read_text(encoding="utf-8"), IF_DESCR)
            self.assertNotIn("3C 4D 5E", (target / "onu-mac.txt").read_text(encoding="utf-8"))
            report = (target / s.REPORT_NAME).read_text(encoding="utf-8")
            self.assertIn("Leak check: passed", report)
            self.assertIn("desc.txt: 'A A' x1", report)
            self.assertNotIn("Synthetic", report)

    def test_dense_mac_batch_passes_leak_check(self):
        # ONUs often come in sequential MAC batches: fakes must never land on another real MAC.
        lines = [
            f".1.3.6.1.4.1.3320.101.10.1.1.3.{i} = Hex-STRING: 00 1A 2B "
            + " ".join(f"{b:02X}" for b in i.to_bytes(3, "big"))
            + " "
            for i in range(1, 20001)
        ]
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "Dense-Olt"
            raw.mkdir()
            (raw / "onu-mac.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            run = s.sanitise_tree(Path(tmp))
        self.assertEqual(run.errors, [])
        out = run.olts[0].outputs["onu-mac.txt"].split("\n")[:-1]
        fakes = {hex_bytes(line) for line in out}
        originals = {hex_bytes(line) for line in lines}
        self.assertEqual(len(fakes), 20000)
        self.assertFalse(fakes & originals)

    def test_refuses_output_inside_private_fixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = s.PRIVATE_ROOT / "snmp-out-should-not-exist"
            code = s.main(["--input", tmp, "--output", str(target)])
            self.assertEqual(code, 2)
            self.assertFalse(target.exists())

    def test_refuses_nested_input_and_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = s.main(["--input", tmp, "--output", str(Path(tmp) / "out")])
            self.assertEqual(code, 2)

    def test_missing_olt_directory_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "raw").mkdir()
            code = s.main(
                ["--input", str(Path(tmp) / "raw"), "--output", str(Path(tmp) / "out"), "--olt", "Nope"]
            )
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
