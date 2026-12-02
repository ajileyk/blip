# BLIP: A Network Monitoring and Performance Analysis System

BLIP is a Windows 11 desktop application for discovering devices on an active
private/local IPv4 subnet, isolating connectivity issues in plain English,
monitoring real-time performance, and generating actionable diagnostic reports.

## Official project details

- **Institution:** West Visayas State University - College of Information and
  Communications Technology (La Paz, Iloilo City)
- **Course:** CCS 234 - Networks and Communications (November–December 2026)
- **Instructor:** Cabillos, Orlando
- **Group 2 (BSCS4A-AI):** Junsay, Myrrhea Belle; Ramiro, Kyla Elijah;
  Sionosa, Meagelleine Rose

## Requirements coverage

### Core & Usability Features
- **FR-1:** Detect active local IPv4 address, subnet mask, default gateway,
  interface, and CIDR network; reject non-private scan targets.
- **FR-2:** Discover local devices with concurrent ICMP checks, Windows ARP
  lookup, reverse-DNS hostnames, offline MAC OUI vendor lookup, role tags
  (`This PC`, `Main Router`), and user-assigned custom nicknames.
- **FR-3 / FR-4:** Scan a subnet or selected device and report average latency,
  maximum latency, and packet loss percentage.
- **FR-5:** Produce actionable HTML and PDF diagnostic reports featuring a
  0–100 Network Health Score, Top 3 Priority Actions, scan-over-scan trend
  comparison, full ping statistics, and a plain-English glossary.
- **FR-6:** Provide scan-driven, risk-ranked security recommendations including
  new/unfamiliar device detection, plain-English open port fix steps, weak
  connectivity alerts, firewall tips, and password reminders.

### Interface, Diagnostics & Reliability Features
- **FR-7 / FR-8:** Provide sidebar navigation (`Dashboard`, `Devices`,
  `Ping Test`, `Reports`, `Security`) and embedded Matplotlib latency charts.
- **FR-9:** Classify devices as Healthy, Slow, or Unreachable with color coding,
  paired with a 0–100 Health Score and Activity Readiness badges (Video Calls,
  HD Streaming, Online Gaming, Browsing).
- **FR-10:** Persist scan sessions, device measurements, known MAC baselines,
  and custom device nicknames in SQLite.
- **FR-11:** Export styled HTML (Jinja2) and PDF (`fpdf2`) Action Plan reports,
  plus a 1-click "Copy Summary for Tech Support" clipboard export.
- **FR-12:** Concurrently check common TCP ports on a selected local host.
- **FR-13:** Run a 1-click **"Wi-Fi vs. Router vs. ISP"** 3-hop troubleshooter
  (adapter check, gateway ping, hardcoded external reachability probe + DNS
  lookup) with plain-English fault isolation.
- **FR-14:** Provide a built-in **"What do these numbers mean?"** plain-English
  metric decoder and tooltips.
- **FR-15:** Support real-time **"Live Watch"** continuous ping monitoring with
  a rolling Matplotlib latency chart.
- **FR-16:** Display live scan progress (`X / N hosts`), mid-scan cancellation,
  and threshold alert banners for high latency or packet loss.

### Non-functional requirements

- A `/24` discovery scan completes in under 60 seconds under normal local
  network conditions and supports clean mid-scan cancellation.
- Subnet and port scanning remain strictly restricted to private/local IPv4
  subnets and hosts (with only a hardcoded single-host connectivity/DNS probe
  for the 3-hop ISP troubleshooter).
- Network operations run in background threads with `root.after()` UI updates so
  the Tkinter interface never freezes.
- Runs on **Windows 11 with Python 3.11+** without
  requiring administrator privileges (falls back from `icmplib` to Windows
  `ping.exe` when raw ICMP permissions are restricted).
- Offline OUI vendor lookup works without an active internet connection.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py