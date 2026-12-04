"""Developer-only script to build blip/data/oui.json from IEEE public OUI CSVs.

Run manually during development (`python tools/update_oui.py`); never executed at runtime.
"""

from __future__ import annotations

import argparse
import csv
from datetime import date
import io
import json
from pathlib import Path
import re
import ssl
import urllib.request


IEEE_CSV_SOURCES: tuple[tuple[str, int], ...] = (
    ("https://standards-oui.ieee.org/oui/oui.csv", 6),
    ("https://standards-oui.ieee.org/oui28/mam.csv", 7),
    ("https://standards-oui.ieee.org/oui36/oui36.csv", 9),
)

_USER_AGENT = "BLIP-OUI-Registry-Builder/1.0 (offline-registry-generator)"

_TRAILING_SUFFIX_RE = re.compile(
    r"(?:[\s,;/-]+)"
    r"(?:"
    r"co\.?\s*,?\s*ltd\.?"
    r"|pte\.?\s*,?\s*ltd\.?"
    r"|sp\.?\s*z\.?\s*o\.?\s*o\.?"
    r"|sdn\.?\s*bhd\.?"
    r"|pty\.?\s*ltd\.?"
    r"|l\.l\.c\.?"
    r"|s\.r\.l\.?"
    r"|s\.a\.?"
    r"|s\.l\.?"
    r"|b\.v\.?"
    r"|n\.v\.?"
    r"|k\.k\.?"
    r"|a/s"
    r"|gmbh"
    r"|incorporated"
    r"|inc\.?"
    r"|corporation"
    r"|corp\.?"
    r"|limited"
    r"|ltd\.?"
    r"|llc"
    r"|plc"
    r"|ag"
    r"|sa"
    r"|co\.?"
    r"|technologies"
    r"|technology"
    r"|electronics"
    r"|electronic"
    r"|communications"
    r"|communication"
    r"|semiconductors"
    r"|semiconductor"
    r"|corporate"
    r"|computers?"
    r")\s*$",
    re.IGNORECASE,
)

# Canonical short names for common home-network and computing hardware vendors.
_VENDOR_ALIASES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^apple\b", re.I), "Apple"),
    (re.compile(r"^tp[- ]?link\b", re.I), "TP-Link"),
    (re.compile(r"^asustek\b|^asus\b", re.I), "ASUS"),
    (re.compile(r"^intel\b", re.I), "Intel"),
    (re.compile(r"^samsung\b", re.I), "Samsung"),
    (re.compile(r"^huawei\b", re.I), "Huawei"),
    (re.compile(r"^xiaomi\b", re.I), "Xiaomi"),
    (re.compile(r"^realtek\b", re.I), "Realtek"),
    (re.compile(r"^espressif\b", re.I), "Espressif"),
    (re.compile(r"^microsoft\b", re.I), "Microsoft"),
    (re.compile(r"^d[- ]?link\b", re.I), "D-Link"),
    (re.compile(r"^linksys\b", re.I), "Linksys"),
    (re.compile(r"^netgear\b", re.I), "Netgear"),
    (re.compile(r"^google\b", re.I), "Google"),
    (re.compile(r"^sony\b", re.I), "Sony"),
    (re.compile(r"^dell\b", re.I), "Dell"),
    (re.compile(r"^hewlett[- ]?packard\b|^hp\b", re.I), "HP"),
    (re.compile(r"^lenovo\b", re.I), "Lenovo"),
    (re.compile(r"^vmware\b", re.I), "VMware"),
    (re.compile(r"^raspberry pi\b", re.I), "Raspberry Pi"),
    (re.compile(r"^vivo\b", re.I), "Vivo"),
    (re.compile(r"^oppo\b|^guangdong oppo\b", re.I), "Oppo"),
    (re.compile(r"^ubiquiti\b", re.I), "Ubiquiti"),
    (re.compile(r"^mikrotik\b|^mikro[^\w]?tik\b", re.I), "MikroTik"),
    (re.compile(r"^synology\b", re.I), "Synology"),
    (re.compile(r"^qnap\b", re.I), "QNAP"),
    (re.compile(r"^broadcom\b", re.I), "Broadcom"),
    (re.compile(r"^qualcomm\b", re.I), "Qualcomm"),
    (re.compile(r"^mediatek\b", re.I), "MediaTek"),
    (re.compile(r"^cisco\b", re.I), "Cisco"),
    (re.compile(r"^lg electronics\b|^lg innotek\b", re.I), "LG"),
    (re.compile(r"^amazon\b", re.I), "Amazon"),
    (re.compile(r"^roku\b", re.I), "Roku"),
    (re.compile(r"^nintendo\b", re.I), "Nintendo"),
    (re.compile(r"^tenda\b|^shenzhen tenda\b", re.I), "Tenda"),
    (re.compile(r"^mercusys\b", re.I), "Mercusys"),
    (re.compile(r"^pcs systemtechnik\b", re.I), "Oracle VirtualBox"),
)


def clean_vendor_name(raw_name: str) -> str:
    """Normalize an IEEE organization name into a concise user-facing vendor label."""
    text = re.sub(r"\s+", " ", str(raw_name or "")).strip().strip('"').strip()
    if not text:
        return ""
    # Normalize missing whitespace after commas before stripping legal entity suffixes.
    text = re.sub(r",(?=\S)", ", ", text)
    for _ in range(4):
        stripped = _TRAILING_SUFFIX_RE.sub("", text).strip(" ,.;/-")
        if stripped == text or not stripped:
            break
        text = stripped
    text = re.sub(r"\s+", " ", text).strip(" ,.;/-")
    for pattern, alias in _VENDOR_ALIASES:
        if pattern.search(text):
            return alias
    if text.isupper():
        text = text.title()
    return text


def parse_ieee_csv(csv_text: str, prefix_len: int) -> dict[str, str]:
    """Extract uppercase hex prefix -> cleaned vendor pairs from one IEEE CSV."""
    entries: dict[str, str] = {}
    reader = csv.DictReader(io.StringIO(csv_text))
    for row in reader:
        assignment = re.sub(r"[^0-9A-Fa-f]", "", str(row.get("Assignment") or "")).upper()
        if len(assignment) != prefix_len:
            continue
        org = clean_vendor_name(str(row.get("Organization Name") or ""))
        if org:
            entries[assignment] = org
    return entries


def _build_ssl_context() -> ssl.SSLContext:
    """Create a strict TLS context that also loads Windows trusted CA certificates when available."""
    context = ssl.create_default_context()
    enum_certs = getattr(ssl, "enum_certificates", None)
    if enum_certs is not None:
        for store in ("ROOT", "CA"):
            try:
                der_certs = bytearray()
                for cert_bytes, encoding, trust in enum_certs(store):
                    if encoding == "x509_asn" and (
                        trust is True or "1.3.6.1.5.5.7.3.1" in (trust or ())
                    ):
                        der_certs.extend(cert_bytes)
                if der_certs:
                    context.load_verify_locations(cadata=bytes(der_certs))
            except OSError:
                continue
    return context


def download_csv(url: str, timeout: float = 30.0) -> str:
    """Download an IEEE OUI CSV with a descriptive User-Agent and explicit timeout."""
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    context = _build_ssl_context()
    with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
        payload = response.read()
    return payload.decode("utf-8", errors="replace")


def build_registry(output_path: Path, timeout: float = 30.0) -> tuple[Path, int]:
    """Fetch MA-L, MA-M, and MA-S tables from IEEE and write minified oui.json."""
    entries: dict[str, str] = {}
    for url, prefix_len in IEEE_CSV_SOURCES:
        print(f"Downloading {url} (prefix={prefix_len})...")
        csv_text = download_csv(url, timeout=timeout)
        parsed = parse_ieee_csv(csv_text, prefix_len)
        entries.update(parsed)
        print(f"  parsed {len(parsed)} entries")

    ordered = dict(sorted(entries.items()))
    payload = {
        "built": date.today().isoformat(),
        "entries": ordered,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path, len(ordered)


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Build blip/data/oui.json from IEEE CSVs.")
    parser.add_argument(
        "--output",
        type=Path,
        default=repo_root / "blip" / "data" / "oui.json",
        help="Destination path for minified oui.json",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="HTTP timeout in seconds per IEEE CSV download",
    )
    args = parser.parse_args(argv)
    output_path, count = build_registry(args.output, timeout=args.timeout)
    print(f"Wrote {count} IEEE OUI entries to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
