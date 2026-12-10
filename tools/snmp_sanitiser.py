#!/usr/bin/env python3
"""Sanitise raw OLT SNMP captures so they can be shared and committed.

Reads net-snmp output (``snmpget``/``snmpwalk -On``) from
``fixtures/private/snmp/<OLT>/*.txt`` and writes sanitised copies to
``fixtures/snmp/<OLT>/``, plus a ``_sanitise-report.txt`` per OLT.

What changes:
- MAC addresses (Hex-STRING of 6 bytes, MAC-shaped STRINGs, MACs inside the
  index of BRIDGE-MIB / Q-BRIDGE-MIB FDB tables) get fake values. The vendor
  part (OUI, first 3 bytes) is kept unless --scramble-oui is given.
- ONU serials (8 bytes: 4-byte vendor ID + 4 bytes) keep the vendor ID and get
  a fake second half.
- IPv4 addresses get fake values from 198.18.0.0/15 (RFC 2544 benchmark range).
- Every other STRING (and every Hex-STRING that decodes to text) is replaced by
  a REDACTED-<hash> token unless it matches a known-safe shape: numbers with
  units, the VSOL "mW (dBm)" power string, interface names such as
  "EPON0/4:43", dates, uptimes and a short list of status words. Long digit
  runs (phone, NID numbers) never pass as safe.
- Unrecognised lines that are not net-snmp messages are removed.

The same original value always maps to the same fake value within one run (so
joins between files still work) and fakes cannot be reversed: they come from
HMAC-SHA256 with a random key that is never stored. Numbers (RX/TX power,
status, distance), OIDs, timestamps and the file layout stay unchanged.

A final check scans the output for any original MAC, serial or IP address and
writes nothing if one is found.

Run from the repository root (Python 3.8+, standard library only):
    python3 tools/snmp_sanitiser.py
    python3 tools/snmp_sanitiser.py --olt Oxygen-Olt
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import re
import secrets
import string
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Set, Tuple, Union

REPO_ROOT = Path(__file__).resolve().parent.parent
PRIVATE_ROOT = REPO_ROOT / "fixtures" / "private"
DEFAULT_INPUT = PRIVATE_ROOT / "snmp"
DEFAULT_OUTPUT = REPO_ROOT / "fixtures" / "snmp"
REPORT_NAME = "_sanitise-report.txt"
MAX_KEY_ATTEMPTS = 5
REMOVED_LINE = "# [snmp_sanitiser] unrecognised line removed"

SYS_DESCR_OID = "1.3.6.1.2.1.1.1.0"
MAC_INDEXED_PREFIXES = (
    "1.3.6.1.2.1.17.4.3.1.",  # BRIDGE-MIB dot1dTpFdbEntry: index = MAC (6 sub-ids)
    "1.3.6.1.2.1.17.7.1.2.2.1.",  # Q-BRIDGE-MIB dot1qTpFdbEntry: index = fdbId.MAC
)
NETSNMP_MESSAGES = (
    "No Such Object",
    "No Such Instance",
    "No more variables left",
    "Timeout: No Response",
    "End of MIB",
    "Error in packet",
    "Reason:",
    "Failed object:",
)
NUMERIC_TYPES = {
    "INTEGER", "Gauge32", "Counter32", "Counter64", "UInteger32", "Timeticks", "OID", "BITS",
}

RECORD_RE = re.compile(r"^(\.?\d+(?:\.\d+)+) = (.*)$")
TYPED_RE = re.compile(
    r"^(STRING|Hex-STRING|INTEGER|Gauge32|Counter32|Counter64|UInteger32|Timeticks|"
    r"IpAddress|OID|BITS|Opaque|Network Address)(: ?)(.*)$",
    re.S,
)
HEX_TOKEN_RE = re.compile(r"[0-9A-Fa-f]{2}")
HEX_LINE_RE = re.compile(r"^\s*(?:[0-9A-Fa-f]{2}\s*)+$")

MAC_SEP6_RE = re.compile(
    r"([0-9A-Fa-f]{1,2})([:-])([0-9A-Fa-f]{1,2})\2([0-9A-Fa-f]{1,2})"
    r"\2([0-9A-Fa-f]{1,2})\2([0-9A-Fa-f]{1,2})\2([0-9A-Fa-f]{1,2})"
)
MAC_SEP4_RE = re.compile(r"[0-9A-Fa-f]{4}([.-])[0-9A-Fa-f]{4}\1[0-9A-Fa-f]{4}")
MAC_PLAIN_RE = re.compile(r"[0-9A-Fa-f]{12}")
SERIAL_VENDOR_RE = re.compile(r"([A-Z]{4})([0-9A-Fa-f]{8})")
SERIAL_HEX_RE = re.compile(r"[0-9A-Fa-f]{16}")
IPV4_RE = re.compile(r"(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})")

EMBEDDED_MAC_RE = re.compile(
    r"(?<![0-9A-Fa-f:-])[0-9A-Fa-f]{2}([:-])[0-9A-Fa-f]{2}(?:\1[0-9A-Fa-f]{2}){4}(?![0-9A-Fa-f:-])"
)
EMBEDDED_IP_RE = re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])")

# Scan patterns for the leak check (wider than the rewrite patterns on purpose).
SCAN_MAC_SEP6_RE = re.compile(
    r"(?<![0-9A-Fa-f:-])([0-9A-Fa-f]{1,2})([:-])([0-9A-Fa-f]{1,2})\2([0-9A-Fa-f]{1,2})"
    r"\2([0-9A-Fa-f]{1,2})\2([0-9A-Fa-f]{1,2})\2([0-9A-Fa-f]{1,2})(?![0-9A-Fa-f:-])"
)
SCAN_MAC_SEP4_RE = re.compile(r"\b[0-9A-Fa-f]{4}([.-])[0-9A-Fa-f]{4}\1[0-9A-Fa-f]{4}\b")
SCAN_HEX12_RE = re.compile(r"\b[0-9A-Fa-f]{12}\b")
SCAN_SERIAL_VENDOR_RE = re.compile(r"\b([A-Z]{4})([0-9A-Fa-f]{8})\b")
SCAN_HEX16_RE = re.compile(r"\b[0-9A-Fa-f]{16}\b")

_UNITS = r"(?:dBm|dB|mW|uW|mV|V|mA|A|C|°C|m|km|%|ms|s|bps|kbps|Mbps|Gbps)"
_IF_KEYWORDS = (
    "epon|gpon|xpon|pon|onu|ont|llid|gigaethernet|tgigaethernet|xgigaethernet|"
    "gigabitethernet|tengigabitethernet|fastethernet|ethernet|eth|ge|xe|xge|vlan|vlanif|"
    "null|loopback|inloopback|meth|mgmt|port-aggregator|aggregator|trunk|gpon_uni|"
    "epon_onu|uni|nni"
)
_STATUS_WORDS = (
    "online|offline|up|down|active|inactive|enable|enabled|disable|disabled|normal|abnormal|"
    "unknown|none|null|n/a|na|los|lof|lofi|dying-gasp|dying_gasp|dyinggasp|power-off|poweroff|"
    "registered|deregistered|deregister|auth|authenticated|lost|standby|auto_config|"
    "auto-config|working|ok|fail|failed|true|false|yes|no|-|--"
)
SAFE_TEXT_RE = re.compile(
    "|".join(
        [
            # number with optional unit; at most 6 integer digits, so phone/NID numbers never pass
            r"[-+]?\d{1,6}(?:\.\d+)?\s*" + _UNITS + "?",
            # VSOL power string, e.g. "0.03 mW (-14.60 dBm)"
            r"[-+]?\d{1,6}(?:\.\d+)?\s*mW\s*\(\s*[-+]?\d{1,6}(?:\.\d+)?\s*dBm\s*\)",
            # interface names, e.g. "EPON0/4:43", "GPON 0/1/0", "GigaEthernet0/1"
            r"(?i:" + _IF_KEYWORDS + r")[ _-]?\d{1,4}(?:[/:.\-]\d{1,4})*",
            # dates and times, e.g. "2026-12-11 10:30:00+06:00"
            r"\d{4}[-/]\d{2}[-/]\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?"
            r"(?:\s*(?:Z|UTC|GMT|[+-]\d{2}:?\d{2}))?",
            # uptimes, e.g. "3 days 04:05:06"
            r"\d{1,5}\s*(?:days?|d)?[ ,]*\d{1,2}:\d{2}:\d{2}(?:\.\d+)?",
            r"(?i:" + _STATUS_WORDS + r")",
        ]
    )
)
OPAQUE_SAFE_RE = re.compile(r"(?:Float|Double|Int64|UInt64|Counter64): [-+0-9.eE]+")
OLT_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


# --------------------------------------------------------------------------- helpers


def _is_filler(data: bytes) -> bool:
    """All-zero or all-0xFF values carry no identity: keep them."""
    return len(data) > 0 and (all(b == 0 for b in data) or all(b == 0xFF for b in data))


def _is_date_and_time(data: bytes) -> bool:
    """SNMPv2-TC DateAndTime (8 or 11 octets)."""
    if len(data) not in (8, 11):
        return False
    year = (data[0] << 8) | data[1]
    ok = (
        1970 <= year <= 2100
        and 1 <= data[2] <= 12
        and 1 <= data[3] <= 31
        and data[4] <= 23
        and data[5] <= 59
        and data[6] <= 60
        and data[7] <= 9
    )
    if ok and len(data) == 11:
        ok = data[8] in (0x2B, 0x2D) and data[9] <= 14 and data[10] <= 59
    return ok


def _is_vendor_id(data: bytes) -> bool:
    upper_or_digit = all(0x30 <= b <= 0x39 or 0x41 <= b <= 0x5A for b in data)
    return upper_or_digit and any(0x41 <= b <= 0x5A for b in data)


def _valid_ipv4(text: str) -> bool:
    m = IPV4_RE.fullmatch(text)
    return bool(m) and all(int(part) <= 255 for part in m.groups())


def _uses_upper(text: str) -> bool:
    letters = [c for c in text if c in "abcdefABCDEF"]
    return bool(letters) and all(c.isupper() for c in letters)


def _overlay_hex(template: str, new_hex: str) -> str:
    """Write new hex digits over the hex digits of template, keeping separators and case."""
    digits = iter(new_hex)
    upper = _uses_upper(template)
    out = []
    for ch in template:
        if ch in string.hexdigits:
            new = next(digits)
            out.append(new.upper() if upper else new.lower())
        else:
            out.append(ch)
    return "".join(out)


def _overlay_hex_tokens(text: str, new: bytes) -> str:
    """Replace each two-digit hex token in text with the next byte of new, keeping layout."""
    values = iter(new)

    def repl(m: "re.Match[str]") -> str:
        fmt = "{:02x}" if any(c in "abcdef" for c in m.group(0)) else "{:02X}"
        return fmt.format(next(values))

    return HEX_TOKEN_RE.sub(repl, text)


def _render_hex(data: bytes, original: str) -> str:
    lower = any(c in "abcdef" for c in "".join(HEX_TOKEN_RE.findall(original)))
    fmt = "{:02x}" if lower else "{:02X}"
    rendered = " ".join(fmt.format(b) for b in data)
    return rendered + " " if original.endswith(" ") else rendered


def _as_text(data: bytes) -> Optional[str]:
    try:
        text = data.decode("utf-8").rstrip("\x00")
    except UnicodeDecodeError:
        return None
    if text and all(ch.isprintable() or ch in "\t\r\n" for ch in text):
        return text
    return None


def shape(text: str) -> str:
    """Structure of a value without its content: letters -> A, digits -> 9, other scripts -> U."""
    s = re.sub(r"[A-Za-z]+", "A", text)
    s = re.sub(r"[0-9]+", "9", s)
    s = re.sub(r"[^\x00-\x7F]+", "U", s)
    s = s.replace("\n", "\\n")
    return s if len(s) <= 40 else s[:40] + "..."


def _string_closed(rest: str) -> bool:
    """True when rest is a complete double-quoted net-snmp string."""
    if len(rest) < 2 or not rest.startswith('"') or not rest.endswith('"'):
        return False
    body = rest[1:-1]
    backslashes = len(body) - len(body.rstrip("\\"))
    return backslashes % 2 == 0


# --------------------------------------------------------------------------- mapping


@dataclass
class Mapper:
    """Deterministic, irreversible, collision-free fake values for one run."""

    key: bytes
    scramble_oui: bool = False
    # Every original value in the run (from a first pass), so no fake equals a real value.
    avoid_macs: Set[bytes] = field(default_factory=set)
    avoid_serials: Set[bytes] = field(default_factory=set)
    avoid_ips: Set[str] = field(default_factory=set)
    macs: Dict[bytes, bytes] = field(default_factory=dict)
    serials: Dict[bytes, bytes] = field(default_factory=dict)
    ips: Dict[str, str] = field(default_factory=dict)
    tokens: Dict[str, str] = field(default_factory=dict)
    _used_macs: Set[bytes] = field(default_factory=set)
    _used_serials: Set[bytes] = field(default_factory=set)
    _used_ips: Set[str] = field(default_factory=set)

    def _digest(self, label: str, data: bytes, counter: int = 0) -> bytes:
        msg = label.encode("ascii") + b"\x00" + counter.to_bytes(4, "big") + b"\x00" + data
        return hmac.new(self.key, msg, hashlib.sha256).digest()

    def mac(self, original: bytes) -> bytes:
        if _is_filler(original):
            return original
        fake = self.macs.get(original)
        if fake is not None:
            return fake
        counter = 0
        while True:
            d = self._digest("mac", original, counter)
            if self.scramble_oui:
                fake = bytes([(d[0] & 0xFC) | 0x02]) + d[1:6]  # locally administered, unicast
            else:
                fake = original[:3] + d[:3]
            if (
                fake != original
                and fake not in self._used_macs
                and fake not in self.avoid_macs
                and not _is_filler(fake)
            ):
                break
            counter += 1
        self.macs[original] = fake
        self._used_macs.add(fake)
        return fake

    def serial(self, original: bytes) -> bytes:
        if _is_filler(original):
            return original
        fake = self.serials.get(original)
        if fake is not None:
            return fake
        counter = 0
        while True:
            fake = original[:4] + self._digest("serial", original, counter)[:4]
            if fake != original and fake not in self._used_serials and fake not in self.avoid_serials:
                break
            counter += 1
        self.serials[original] = fake
        self._used_serials.add(fake)
        return fake

    def ip(self, original: str) -> str:
        if original in ("0.0.0.0", "255.255.255.255") or original.startswith("127."):
            return original
        fake = self.ips.get(original)
        if fake is not None:
            return fake
        counter = 0
        base = (198 << 24) | (18 << 16)
        while True:
            n = int.from_bytes(self._digest("ip", original.encode("ascii"), counter)[:4], "big")
            value = base + 1 + n % ((1 << 17) - 2)
            fake = ".".join(str((value >> shift) & 0xFF) for shift in (24, 16, 8, 0))
            if fake != original and fake not in self._used_ips and fake not in self.avoid_ips:
                break
            counter += 1
        self.ips[original] = fake
        self._used_ips.add(fake)
        return fake

    def token(self, original: str) -> str:
        fake = self.tokens.get(original)
        if fake is None:
            data = original.encode("utf-8", "surrogateescape")
            fake = "REDACTED-" + self._digest("text", data).hex()[:10]
            self.tokens[original] = fake
        return fake

    def binary(self, original: bytes) -> bytes:
        out = b""
        counter = 0
        while len(out) < len(original):
            out += self._digest("bin", original, counter)
            counter += 1
        return out[: len(original)]


# --------------------------------------------------------------------------- sanitising


@dataclass
class Record:
    oid: str
    value: str


@dataclass
class FileStats:
    counts: Counter = field(default_factory=Counter)
    shapes: Counter = field(default_factory=Counter)


class CaptureSanitiser:
    """Rewrites net-snmp output text with fake identifiers."""

    def __init__(self, mapper: Mapper) -> None:
        self.m = mapper
        self.redacted_originals: Set[str] = set()

    # ---- parsing

    def sanitise(self, text: str, stats: FileStats) -> str:
        newline = "\r\n" if "\r\n" in text else "\n"
        lines = text.replace("\r\n", "\n").split("\n")
        items: List[Union[Record, str]] = []
        for line in lines:
            m = RECORD_RE.match(line)
            last = items[-1] if items and isinstance(items[-1], Record) else None
            if m:
                items.append(Record(m.group(1), m.group(2)))
            elif last is not None and self._continues(last, line):
                last.value += "\n" + line
            else:
                items.append(line)
        out = [
            self._render_record(item, stats) if isinstance(item, Record) else self._loose(item, stats)
            for item in items
        ]
        return newline.join(piece.replace("\n", newline) for piece in out)

    @staticmethod
    def _continues(record: Record, line: str) -> bool:
        m = TYPED_RE.match(record.value)
        if m is None:
            rest = record.value
            return rest.startswith('"') and not _string_closed(rest)
        typ, _, rest = m.groups()
        if typ == "STRING":
            return rest.startswith('"') and not _string_closed(rest)
        if typ == "Hex-STRING":
            return bool(HEX_LINE_RE.match(line))
        return False

    # ---- records

    def _render_record(self, record: Record, stats: FileStats) -> str:
        stats.counts["records"] += 1
        bare = record.oid.lstrip(".")
        oid = self._sanitise_oid(record.oid, stats)
        return f"{oid} = {self._sanitise_value(bare, record.value, stats)}"

    def _sanitise_oid(self, oid: str, stats: FileStats) -> str:
        bare = oid.lstrip(".")
        for prefix in MAC_INDEXED_PREFIXES:
            if not bare.startswith(prefix):
                continue
            parts = bare[len(prefix):].split(".")
            if len(parts) < 7 or not all(p.isdigit() and int(p) <= 255 for p in parts[-6:]):
                continue
            fake = self.m.mac(bytes(int(p) for p in parts[-6:]))
            stats.counts["mac_in_oid"] += 1
            new = prefix + ".".join(parts[:-6] + [str(b) for b in fake])
            return ("." if oid.startswith(".") else "") + new
        return oid

    def _sanitise_value(self, oid: str, value: str, stats: FileStats) -> str:
        m = TYPED_RE.match(value)
        if m is None:
            stripped = value.strip()
            if stripped.startswith('"'):
                return self._sanitise_string(oid, value, stats)
            if stripped == "" or any(stripped.startswith(msg) for msg in NETSNMP_MESSAGES):
                return value
            return self._redact(value, stats)
        typ, sep, rest = m.groups()
        if typ in NUMERIC_TYPES:
            new = rest
        elif typ == "STRING":
            new = self._sanitise_string(oid, rest, stats)
        elif typ == "Hex-STRING":
            new = self._sanitise_hex(oid, rest, stats)
        elif typ == "IpAddress":
            ip = rest.strip()
            if _valid_ipv4(ip):
                stats.counts["ip"] += 1
                new = rest.replace(ip, self.m.ip(ip))
            else:
                new = self._redact(rest, stats)
        elif typ == "Network Address":
            new = self._sanitise_network_address(rest, stats)
        elif typ == "Opaque":
            new = rest if OPAQUE_SAFE_RE.fullmatch(rest.strip()) else self._redact(rest, stats)
        else:  # pragma: no cover - TYPED_RE lists every handled type
            new = self._redact(rest, stats)
        return f"{typ}{sep}{new}"

    def _sanitise_network_address(self, rest: str, stats: FileStats) -> str:
        tokens = HEX_TOKEN_RE.findall(rest)
        if len(tokens) != 4:
            return self._redact(rest, stats)
        ip = ".".join(str(int(t, 16)) for t in tokens)
        fake = self.m.ip(ip)
        stats.counts["ip"] += 1
        return _overlay_hex_tokens(rest, bytes(int(p) for p in fake.split(".")))

    def _sanitise_string(self, oid: str, rest: str, stats: FileStats) -> str:
        if _string_closed(rest):
            return '"' + self._sanitise_text(oid, rest[1:-1], stats) + '"'
        return self._sanitise_text(oid, rest, stats)

    def _sanitise_text(self, oid: str, text: str, stats: FileStats) -> str:
        if text == "":
            return text
        fake_mac = self._fake_mac_text(text)
        if fake_mac is not None:
            stats.counts["mac"] += 1
            return fake_mac
        fake_serial = self._fake_serial_text(text)
        if fake_serial is not None:
            stats.counts["serial"] += 1
            return fake_serial
        if _valid_ipv4(text):
            stats.counts["ip"] += 1
            return self.m.ip(text)
        if oid == SYS_DESCR_OID:
            stats.counts["sysdescr_kept"] += 1
            return EMBEDDED_MAC_RE.sub(lambda m: self._count_mac(m.group(0), stats), text)
        if SAFE_TEXT_RE.fullmatch(text):
            stats.counts["text_kept"] += 1
            return text
        return self._redact(text, stats)

    def _count_mac(self, text: str, stats: FileStats) -> str:
        stats.counts["mac"] += 1
        fake = self._fake_mac_text(text)
        return text if fake is None else fake

    def _fake_mac_text(self, text: str) -> Optional[str]:
        m = MAC_SEP6_RE.fullmatch(text)
        if m:
            groups = [m.group(i) for i in (1, 3, 4, 5, 6, 7)]
            fake = self.m.mac(bytes(int(g, 16) for g in groups))
            upper = _uses_upper(text)
            if all(len(g) == 2 for g in groups):
                fmt = "{:02X}" if upper else "{:02x}"
            else:
                fmt = "{:X}" if upper else "{:x}"
            return m.group(2).join(fmt.format(b) for b in fake)
        if MAC_SEP4_RE.fullmatch(text) or MAC_PLAIN_RE.fullmatch(text):
            original = bytes.fromhex(re.sub(r"[^0-9A-Fa-f]", "", text))
            return _overlay_hex(text, self.m.mac(original).hex())
        return None

    def _fake_serial_text(self, text: str) -> Optional[str]:
        m = SERIAL_VENDOR_RE.fullmatch(text)
        if m:
            original = m.group(1).encode("ascii") + bytes.fromhex(m.group(2))
            return m.group(1) + _overlay_hex(m.group(2), self.m.serial(original)[4:].hex())
        if SERIAL_HEX_RE.fullmatch(text):
            return _overlay_hex(text, self.m.serial(bytes.fromhex(text)).hex())
        return None

    def _sanitise_hex(self, oid: str, rest: str, stats: FileStats) -> str:
        data = bytes(int(t, 16) for t in HEX_TOKEN_RE.findall(rest))
        if not data or len(data) <= 4 or _is_filler(data) or _is_date_and_time(data):
            stats.counts["hex_kept"] += 1
            return rest
        if len(data) == 6:
            stats.counts["mac"] += 1
            return _overlay_hex_tokens(rest, self.m.mac(data))
        if len(data) == 8 and _is_vendor_id(data[:4]):
            stats.counts["serial"] += 1
            return _overlay_hex_tokens(rest, self.m.serial(data))
        text = _as_text(data)
        if text is not None:
            new_text = self._sanitise_text(oid, text, stats)
            if new_text == text:
                return rest
            return _render_hex(new_text.encode("utf-8"), rest)
        stats.counts["binary"] += 1
        return _overlay_hex_tokens(rest, self.m.binary(data))

    def _redact(self, text: str, stats: FileStats) -> str:
        stats.counts["redacted"] += 1
        stats.shapes[shape(text)] += 1
        self.redacted_originals.add(text)
        return self.m.token(text)

    # ---- loose lines

    def _loose(self, line: str, stats: FileStats) -> str:
        if line.strip() == "":
            return line
        stats.counts["loose_lines"] += 1
        if any(msg in line for msg in NETSNMP_MESSAGES):
            line = EMBEDDED_IP_RE.sub(lambda m: self._fake_embedded_ip(m.group(0), stats), line)
            return EMBEDDED_MAC_RE.sub(lambda m: self._count_mac(m.group(0), stats), line)
        stats.counts["loose_removed"] += 1
        stats.shapes[shape(line)] += 1
        self.redacted_originals.add(line)
        return REMOVED_LINE

    def _fake_embedded_ip(self, text: str, stats: FileStats) -> str:
        if not _valid_ipv4(text):
            return text
        stats.counts["ip"] += 1
        return self.m.ip(text)

    # ---- leak check

    def find_leaks(self, outputs: Dict[str, str]) -> Tuple[List[str], List[str]]:
        """Scan output text for any original identifier.

        Returns (errors, warnings). Errors name only the file and the kind of value.
        """
        macs = set(self.m.macs)
        serials = set(self.m.serials)
        ips = set(self.m.ips)
        errors: List[str] = []
        warnings: List[str] = []
        for name, text in outputs.items():
            found: Counter = Counter()
            for mac in _scan_macs(text):
                if mac in macs:
                    found["MAC"] += 1
            for serial in _scan_serials(text):
                if serial in serials:
                    found["serial"] += 1
            for ip in _scan_ips(text):
                if ip in ips:
                    found["IP address"] += 1
            for kind, count in sorted(found.items()):
                errors.append(f"{name}: {count} original {kind} value(s) still present")
            hits = sum(1 for s in self.redacted_originals if len(s) >= 6 and s in text)
            if hits:
                warnings.append(
                    f"{name}: {hits} redacted value(s) also appear elsewhere in the file "
                    "(for example inside the kept sysDescr); review before sharing"
                )
        return errors, warnings


def _hex_runs(text: str) -> Iterator[List[str]]:
    run: List[str] = []
    for line in text.split("\n"):
        if "Hex-STRING:" in line:
            if run:
                yield run
            run = HEX_TOKEN_RE.findall(line.split("Hex-STRING:", 1)[1])
        elif run and HEX_LINE_RE.match(line):
            run.extend(HEX_TOKEN_RE.findall(line))
        elif run:
            yield run
            run = []
    if run:
        yield run


def _windows(tokens: Sequence[str], size: int) -> Iterator[bytes]:
    for i in range(len(tokens) - size + 1):
        yield bytes(int(t, 16) for t in tokens[i : i + size])


def _scan_macs(text: str) -> Iterable[bytes]:
    for m in SCAN_MAC_SEP6_RE.finditer(text):
        yield bytes(int(m.group(i), 16) for i in (1, 3, 4, 5, 6, 7))
    for regex in (SCAN_MAC_SEP4_RE, SCAN_HEX12_RE):
        for m in regex.finditer(text):
            yield bytes.fromhex(re.sub(r"[^0-9A-Fa-f]", "", m.group(0)))
    for run in _hex_runs(text):
        yield from _windows(run, 6)
    for line in text.split("\n"):
        m = RECORD_RE.match(line)
        if not m:
            continue
        bare = m.group(1).lstrip(".")
        for prefix in MAC_INDEXED_PREFIXES:
            if bare.startswith(prefix):
                parts = bare[len(prefix):].split(".")
                if len(parts) >= 7 and all(p.isdigit() and int(p) <= 255 for p in parts[-6:]):
                    yield bytes(int(p) for p in parts[-6:])


def _scan_serials(text: str) -> Iterable[bytes]:
    for m in SCAN_SERIAL_VENDOR_RE.finditer(text):
        yield m.group(1).encode("ascii") + bytes.fromhex(m.group(2))
    for m in SCAN_HEX16_RE.finditer(text):
        yield bytes.fromhex(m.group(0))
    for run in _hex_runs(text):
        yield from _windows(run, 8)


def _scan_ips(text: str) -> Iterable[str]:
    for line in text.split("\n"):
        m = RECORD_RE.match(line)
        part = m.group(2) if m else line
        for ip in EMBEDDED_IP_RE.findall(part):
            yield ip


# --------------------------------------------------------------------------- runner


@dataclass
class OltResult:
    name: str
    outputs: Dict[str, str] = field(default_factory=dict)
    stats: Dict[str, FileStats] = field(default_factory=dict)


@dataclass
class RunResult:
    olts: List[OltResult]
    errors: List[str]
    warnings: List[str]


def _is_within(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def check_paths(input_dir: Path, output_dir: Path) -> None:
    inp = input_dir.resolve()
    out = output_dir.resolve()
    if _is_within(out, PRIVATE_ROOT.resolve()):
        raise ValueError(f"refusing to write inside {PRIVATE_ROOT}: output must be shareable")
    if _is_within(out, inp) or _is_within(inp, out):
        raise ValueError("input and output directories must not contain each other")
    if not inp.is_dir():
        raise ValueError(f"input directory not found: {inp}")


def _olt_dirs(input_dir: Path, only: Optional[Sequence[str]]) -> Tuple[List[Path], List[str]]:
    warnings: List[str] = []
    dirs: List[Path] = []
    for path in sorted(p for p in input_dir.iterdir() if p.is_dir()):
        if only and path.name not in only:
            continue
        if not OLT_NAME_RE.match(path.name):
            warnings.append(f"skipped directory with unsafe name: {path.name!r}")
            continue
        dirs.append(path)
    if only:
        missing = sorted(set(only) - {d.name for d in dirs})
        warnings.extend(f"OLT directory not found: {name}" for name in missing)
    return dirs, warnings


def sanitise_tree(
    input_dir: Path,
    olts: Optional[Sequence[str]] = None,
    scramble_oui: bool = False,
    key: Optional[bytes] = None,
) -> RunResult:
    dirs, warnings = _olt_dirs(input_dir, olts)
    raw: Dict[str, Dict[str, str]] = {}
    for d in dirs:
        files = sorted(p for p in d.glob("*.txt") if p.is_file() and p.name != REPORT_NAME)
        raw[d.name] = {
            p.name: p.read_bytes().decode("utf-8", "surrogateescape") for p in files
        }

    # First pass: collect every original identifier, so the real pass can avoid them.
    survey = Mapper(secrets.token_bytes(32), scramble_oui)
    surveyor = CaptureSanitiser(survey)
    for files in raw.values():
        for text in files.values():
            surveyor.sanitise(text, FileStats())

    attempts = 1 if key is not None else MAX_KEY_ATTEMPTS
    errors: List[str] = []
    results: List[OltResult] = []
    for _ in range(attempts):
        mapper = Mapper(
            key if key is not None else secrets.token_bytes(32),
            scramble_oui,
            avoid_macs=set(survey.macs),
            avoid_serials=set(survey.serials),
            avoid_ips=set(survey.ips),
        )
        sanitiser = CaptureSanitiser(mapper)
        results = []
        for olt_name, files in raw.items():
            result = OltResult(olt_name)
            for file_name, text in files.items():
                stats = FileStats()
                result.outputs[file_name] = sanitiser.sanitise(text, stats)
                result.stats[file_name] = stats
            results.append(result)
        all_outputs = {
            f"{r.name}/{name}": text for r in results for name, text in r.outputs.items()
        }
        errors, leak_warnings = sanitiser.find_leaks(all_outputs)
        if not errors:
            warnings.extend(leak_warnings)
            break
    return RunResult(results, errors, warnings)


def build_report(result: OltResult, warnings: Sequence[str]) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"Sanitised SNMP capture: {result.name}",
        f"Generated by tools/snmp_sanitiser.py at {now}",
        "",
        "Per file (records; values changed by kind):",
    ]
    kinds = ("mac", "mac_in_oid", "serial", "ip", "redacted", "binary", "loose_removed")
    for name, stats in sorted(result.stats.items()):
        detail = ", ".join(f"{k}={stats.counts[k]}" for k in kinds if stats.counts[k])
        lines.append(f"  {name}: records={stats.counts['records']}" + (f", {detail}" if detail else ""))
    lines += ["", "Redacted value shapes (letters=A, digits=9, other scripts=U), most common first:"]
    any_shape = False
    for name, stats in sorted(result.stats.items()):
        for value_shape, count in stats.shapes.most_common(20):
            lines.append(f"  {name}: {value_shape!r} x{count}")
            any_shape = True
    if not any_shape:
        lines.append("  (none)")
    prefix = result.name + "/"
    own_warnings = [w for w in warnings if w.startswith(prefix)]
    lines += ["", "Warnings:"] + ([f"  {w}" for w in own_warnings] or ["  (none)"])
    lines += [
        "",
        "Leak check: passed (no original MAC, serial or IP address found in the output).",
        "Review this report and the files before committing them.",
        "",
    ]
    return "\n".join(lines)


def write_outputs(run: RunResult, output_dir: Path) -> List[Path]:
    written: List[Path] = []
    for result in run.olts:
        target = output_dir / result.name
        target.mkdir(parents=True, exist_ok=True)
        for name, text in result.outputs.items():
            path = target / name
            path.write_bytes(text.encode("utf-8", "surrogateescape"))
            written.append(path)
        report = target / REPORT_NAME
        report.write_bytes(build_report(result, run.warnings).encode("utf-8"))
        written.append(report)
    return written


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sanitise raw OLT snmpwalk captures (fixtures/private/snmp -> fixtures/snmp)."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="raw captures root")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="sanitised copies root")
    parser.add_argument("--olt", action="append", help="only this OLT directory (repeatable)")
    parser.add_argument(
        "--scramble-oui", action="store_true", help="also replace the vendor part of MAC addresses"
    )
    args = parser.parse_args(argv)

    try:
        check_paths(args.input, args.output)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    run = sanitise_tree(args.input, args.olt, args.scramble_oui)
    for warning in run.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    if run.errors:
        print("LEAK CHECK FAILED - nothing was written:", file=sys.stderr)
        for error in run.errors:
            print(f"  {error}", file=sys.stderr)
        return 1
    if not run.olts:
        print("error: no OLT directories found", file=sys.stderr)
        return 2

    write_outputs(run, args.output)
    for result in run.olts:
        totals: Counter = Counter()
        for stats in result.stats.values():
            totals.update(stats.counts)
        print(
            f"{result.name}: {len(result.outputs)} file(s), {totals['records']} records, "
            f"{totals['mac'] + totals['mac_in_oid']} MAC, {totals['serial']} serial, "
            f"{totals['ip']} IP, {totals['redacted']} redacted, {totals['binary']} binary, "
            f"{totals['loose_removed']} line(s) removed -> {args.output / result.name}"
        )
    print("Leak check passed. Review each _sanitise-report.txt before committing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
