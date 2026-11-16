# BLIP

BLIP (A Network Monitoring and Performance Analysis System) is a Windows
desktop application for inspecting local network devices and performance.

## Core features

- Detect the host IP address, active interface, and subnet.
- Discover devices and measure latency and packet loss.
- Store scan history in a local SQLite database.
- Display device status and latency charts.
- Generate HTML/PDF diagnostic reports and security recommendations.

## Tech stack

Python 3.11+, Tkinter/ttk, `socket`, `ipaddress`, `subprocess`, `psutil`,
`icmplib`, `concurrent.futures`, SQLite, Jinja2, fpdf2, and matplotlib.

## Project structure

```text
main.py
blip/
├── core/                 # Network scanning and analysis
├── database/             # SQLite persistence
├── gui/                  # Tkinter dashboard
└── reporting/            # HTML and PDF reports
templates/                # Jinja2 templates
tests/                    # Unit tests
```

## Setup and installation

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

The application creates `blip_history.db` in the project directory on first
run.

## Team members and contributors

Add team members and contributors here.