# BLIP System Design and Architecture

## 1. Architectural overview

BLIP is a local-first Windows desktop application. The presentation layer
communicates with the scanning, analysis, persistence, and reporting modules
through Python APIs. No scan target leaves the private/local subnet boundary.

```mermaid
flowchart TB
    User["Network administrator"]
    UI["Tkinter/ttk desktop UI<br/>Dashboard - Devices - Ping - Reports - Security"]
    Workers["Background workers<br/>threading + ThreadPoolExecutor"]
    Core["Core services"]
    Scanner["Scanner<br/>psutil - socket - ipaddress<br/>icmplib - arp -a - TCP connect"]
    Analyzer["Analyzer<br/>metrics - status classification<br/>security recommendations"]
    DB[("SQLite<br/>blip_history.db")]
    Report["Reporting<br/>Jinja2 HTML - optional fpdf2 PDF"]
    Local["Private local network<br/>ICMP hosts - ARP table - reverse DNS"]
    Files["Exported reports"]

    User --> UI
    UI --> Workers
    Workers --> Core
    Core --> Scanner
    Core --> Analyzer
    Scanner <--> Local
    Scanner --> Analyzer
    Analyzer --> DB
    Scanner --> DB
    DB --> UI
    DB --> Report
    Analyzer --> Report
    Report --> Files
```

## 2. Component responsibilities

| Component | Responsibility | Main implementation |
|---|---|---|
| Application entry point | Initialize the database and start Tkinter | `main.py` |
| GUI | Five-page navigation, charts, controls, status feedback | `blip/gui/app_window.py` |
| Network detection | Find active IPv4 address, netmask, interface, and CIDR | `get_local_network_info()` |
| Discovery | Concurrent ICMP sweep, ARP/MAC parsing, hostname lookup | `discover_devices()` |
| Performance | Per-device and targeted ping latency/loss metrics | `ping_metrics()` |
| Port discovery | Check common TCP ports on a selected private host | `scan_ports()` |
| Analysis | Healthy/Slow/Unreachable classification and recommendations | `blip/core/analyzer.py` |
| Persistence | Store scan sessions and device measurements | `blip/database/db_manager.py` |
| Reporting | Render HTML and optionally PDF reports | `blip/reporting/report_generator.py` |

## 3. Scan and analysis sequence

All network operations run away from the Tkinter event loop. Results return to
the UI through `root.after()`, which keeps widget updates on the main thread.

```mermaid
sequenceDiagram
    actor User
    participant UI as Tkinter_UI
    participant Worker as Background_Worker
    participant Scanner
    participant Network as Private_Subnet
    participant Analyzer
    participant DB as SQLite

    User->>UI: Start Network Scan
    UI->>Worker: Start discovery thread
    Worker->>Scanner: get_local_network_info()
    Scanner->>Network: Detect active interface
    Network-->>Scanner: IPv4 address + netmask
    Scanner-->>Worker: Private CIDR subnet
    Worker->>Scanner: discover_devices(subnet)
    par Concurrent host checks
        Scanner->>Network: ICMP ping
        Scanner->>Network: Read ARP table
        Scanner->>Network: Reverse DNS lookup
    end
    Network-->>Scanner: Reachability and identity data
    Scanner-->>Worker: Device metrics
    Worker->>Analyzer: classify_status(metrics)
    Analyzer-->>Worker: Health state and alerts
    Worker->>DB: save_scan(session, devices)
    DB-->>Worker: Scan ID
    Worker-->>UI: root.after(results)
    UI-->>User: Counters, table, chart, security alerts
```

## 4. Local-network boundary

```mermaid
flowchart LR
    BLIP["BLIP application"]
    Validate{"Private IPv4<br/>network or host?"}
    Router["Local router"]
    Devices["Local devices"]
    Public["Public Internet"]
    Reject["Reject with structured error"]

    BLIP --> Validate
    Validate -- Yes --> Router
    Router --> Devices
    Validate -- No --> Reject
    BLIP -.-> Public
```

`validate_scan_network()` accepts only private IPv4 networks. `scan_ports()`
applies the same restriction to individual hosts. This is a deliberate safety
and scope boundary: BLIP is intended for performance analysis of the local
network, not general Internet scanning.

## 5. Persistence design

```mermaid
erDiagram
    SCANS ||--o{ DEVICES : contains
    SCANS {
        integer id PK
        string scan_id
        datetime timestamp
        string subnet
        float duration_sec
    }
    DEVICES {
        integer id PK
        integer scan_id FK
        string ip_address
        string hostname
        string mac_address
        float avg_latency
        float max_latency
        float packet_loss
        string status
        json open_ports
    }
```

One `scans` row represents a complete discovery session. Each responding or
measured device is stored in `devices` and linked through `scan_id`. Open ports
are serialized as JSON so the schema remains lightweight and SQLite-friendly.

## 6. Threading and error-handling model

1. The UI starts a daemon worker for subnet scans, targeted pings, and port
   scans.
2. Discovery uses a bounded `ThreadPoolExecutor` to check hosts concurrently.
3. ICMP permission failures fall back to the Windows `ping` command.
4. Timeouts, unavailable ARP, reverse-DNS failures, and disconnected-network
   errors become empty/unknown values or user-visible status messages.
5. Only the Tkinter main thread mutates widgets.

This design supports the non-functional target of completing a normal `/24`
scan in under 60 seconds while keeping the interface responsive.
