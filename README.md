# BLIP: A Network Monitoring and Performance Analysis System

BLIP is a Windows desktop application for monitoring devices and analyzing
performance on the active private/local IPv4 subnet.

## Official project details

- **Institution:** West Visayas State University - College of Information and
  Communications Technology (La Paz, Iloilo City)
- **Course:** CCS 234 - Networks and Communications (November 2026)
- **Instructor:** Cabillos, Orlando
- **Group 2 (BSCS4A-AI):** Junsay, Myrrhea Belle; Ramiro, Kyla Elijah;
  Sionosa, Meagelleine Rose

## Requirements coverage

- **FR-1:** Detect active local IPv4 address, subnet mask, interface, and CIDR
  network; reject non-private scan targets.
- **FR-2:** Discover local devices with concurrent ICMP checks, Windows ARP
  lookup, and reverse-DNS hostnames.
- **FR-3 / FR-4:** Scan a subnet or selected device and report average/max
  latency and packet loss.
- **FR-5:** Produce a styled HTML diagnostic report (with optional PDF export).
- **FR-6:** Provide scan-driven warnings and firewall/password hardening tips.
- **FR-7 / FR-8:** Provide sidebar navigation and an embedded latency chart.
- **FR-9:** Classify devices as Healthy, Slow, or Unreachable with color coding.
- **FR-10:** Persist scan history and device metrics in SQLite.
- **FR-11:** Include network, performance, device, ping, and security sections
  in reports.
- **FR-12:** Concurrently check common TCP ports on a selected local host.

### Non-functional requirements

- A `/24` discovery scan is optimized for completion well under 60 seconds
  under normal local-network conditions.
- Scanning is restricted to private/local IPv4 subnets and hosts.
- Network work runs in background threads so the Tkinter interface remains
  responsive.
- Errors such as disconnected networks, ICMP permission failures, timeouts,
  and unavailable reverse DNS are handled as structured results or messages.
- The application targets Windows with Python 3.11 or newer.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

The application creates `blip_history.db` in the project directory. Run the
unit tests with `python -m pytest`.

## Project structure

```text
main.py
blip/
├── core/                 # Network scanning, metrics, and analysis
├── database/             # SQLite persistence
├── gui/                  # Tkinter sidebar application
└── reporting/            # Jinja2 HTML and optional PDF reports
templates/                # Report templates
tests/                    # Unit tests
```

## System design and architecture

See [docs/system-design.md](docs/system-design.md) for the architecture,
component responsibilities, scan sequence, local-network boundary, threading
model, and SQLite entity-relationship diagram.
