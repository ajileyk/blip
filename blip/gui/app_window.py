"""Tkinter multi-page BLIP application window."""

from __future__ import annotations

import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from blip.core.analyzer import calculate_statistics, classify_status, security_recommendations
from blip.core.scanner import (
    discover_devices,
    get_local_network_info,
    ping_metrics,
    scan_ports,
)
from blip.database.db_manager import DatabaseManager
from blip.reporting.report_generator import generate_html_report

try:
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
except ImportError:  # pragma: no cover - optional in minimal installations
    FigureCanvasTkAgg = None
    Figure = None


class BlipApp(tk.Tk):
    """Five-view desktop dashboard with background network operations."""

    def __init__(self, database: DatabaseManager | None = None) -> None:
        super().__init__()
        self.title("BLIP Network Monitor")
        self.geometry("1120x700")
        self.minsize(900, 600)
        self.database = database or DatabaseManager()
        self.database.initialize()
        self.network_info = get_local_network_info()
        self.devices: list[dict[str, object]] = []
        self._pages: dict[str, ttk.Frame] = {}
        self.status = tk.StringVar(value="Ready")
        self._build_layout()

    def _build_layout(self) -> None:
        sidebar = ttk.Frame(self, padding=12)
        sidebar.pack(side=tk.LEFT, fill=tk.Y)
        ttk.Label(sidebar, text="BLIP", font=("TkDefaultFont", 20, "bold")).pack(pady=(0, 20))
        for name in ("Dashboard", "Devices", "Ping Test", "Reports", "Security"):
            ttk.Button(sidebar, text=name, command=lambda view=name: self.show_page(view)).pack(
                fill=tk.X, pady=3
            )
        ttk.Label(sidebar, textvariable=self.status, wraplength=140).pack(side=tk.BOTTOM, pady=10)
        self.content = ttk.Frame(self, padding=16)
        self.content.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        self._pages = {
            "Dashboard": self._dashboard_page(),
            "Devices": self._devices_page(),
            "Ping Test": self._ping_page(),
            "Reports": self._reports_page(),
            "Security": self._security_page(),
        }
        self.show_page("Dashboard")

    def show_page(self, name: str) -> None:
        for page in self._pages.values():
            page.pack_forget()
        self._pages[name].pack(fill=tk.BOTH, expand=True)

    def _dashboard_page(self) -> ttk.Frame:
        page = ttk.Frame(self.content)
        ttk.Label(page, text="Dashboard", font=("TkDefaultFont", 18, "bold")).pack(anchor=tk.W)
        info = f"Local IP: {self.network_info.ip_address}   Subnet: {self.network_info.subnet}"
        ttk.Label(page, text=info).pack(anchor=tk.W, pady=8)
        ttk.Button(page, text="Start Network Scan", command=self.start_scan).pack(anchor=tk.W)
        self.counters = tk.StringVar(value="Total: 0   Healthy: 0   Slow: 0   Unreachable: 0")
        ttk.Label(page, textvariable=self.counters, font=("TkDefaultFont", 12)).pack(anchor=tk.W, pady=16)
        self.chart_frame = ttk.Frame(page)
        self.chart_frame.pack(fill=tk.BOTH, expand=True)
        self._draw_chart([])
        return page

    def _draw_chart(self, devices: list[dict[str, object]]) -> None:
        for child in self.chart_frame.winfo_children():
            child.destroy()
        if Figure is None or FigureCanvasTkAgg is None:
            ttk.Label(self.chart_frame, text="Install matplotlib to display latency charts.").pack()
            return
        figure = Figure(figsize=(7, 3.2), dpi=100)
        axis = figure.add_subplot(111)
        labels = [str(d.get("ip_address", "")) for d in devices]
        values = [float(d.get("avg_latency_ms") or d.get("latency_ms") or 0) for d in devices]
        axis.bar(labels, values, color="#216869")
        axis.set_ylabel("Average latency (ms)")
        axis.tick_params(axis="x", labelrotation=45, labelsize=8)
        figure.tight_layout()
        FigureCanvasTkAgg(figure, master=self.chart_frame).get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def _devices_page(self) -> ttk.Frame:
        page = ttk.Frame(self.content)
        ttk.Label(page, text="Devices", font=("TkDefaultFont", 18, "bold")).pack(anchor=tk.W)
        ttk.Button(page, text="Scan ports for selected device", command=self.start_port_scan).pack(
            anchor=tk.W, pady=8
        )
        columns = ("hostname", "ip", "mac", "avg", "max", "loss", "status", "ports")
        self.device_table = ttk.Treeview(page, columns=columns, show="headings")
        headings = {
            "hostname": "Hostname", "ip": "IP", "mac": "MAC Address", "avg": "Avg Latency",
            "max": "Max Latency", "loss": "Packet Loss %", "status": "Status", "ports": "Open Ports",
        }
        for column in columns:
            self.device_table.heading(column, text=headings[column], command=lambda c=column: self._sort_devices(c))
            self.device_table.column(column, width=110)
        self.device_table.tag_configure("Healthy", foreground="#18794e")
        self.device_table.tag_configure("Slow", foreground="#a16207")
        self.device_table.tag_configure("Unreachable", foreground="#b91c1c")
        self.device_table.pack(fill=tk.BOTH, expand=True)
        return page

    def _sort_devices(self, column: str) -> None:
        items = [(self.device_table.set(item, column), item) for item in self.device_table.get_children()]
        for index, (_, item) in enumerate(sorted(items, key=lambda value: value[0])):
            self.device_table.move(item, "", index)

    def _refresh_devices(self) -> None:
        for item in self.device_table.get_children():
            self.device_table.delete(item)
        for device in self.devices:
            status = str(device.get("status", "Unreachable"))
            self.device_table.insert(
                "", tk.END,
                values=(
                    device.get("hostname", "Unknown"), device.get("ip_address", ""),
                    device.get("mac_address", "Unknown"), device.get("avg_latency_ms", "—"),
                    device.get("max_latency_ms", "—"), device.get("packet_loss_pct", 100),
                    status, ", ".join(map(str, device.get("open_ports", []))) or "—",
                ),
                tags=(status,),
            )
        counts = {status: sum(d.get("status") == status for d in self.devices)
                  for status in ("Healthy", "Slow", "Unreachable")}
        self.counters.set(
            f"Total: {len(self.devices)}   Healthy: {counts['Healthy']}   "
            f"Slow: {counts['Slow']}   Unreachable: {counts['Unreachable']}"
        )
        self._draw_chart(self.devices)

    def start_scan(self) -> None:
        self.status.set("Scanning local subnet...")
        threading.Thread(target=self._scan_worker, daemon=True).start()

    def _scan_worker(self) -> None:
        started = time.perf_counter()
        try:
            devices = discover_devices(self.network_info.subnet)
            for device in devices:
                device["status"] = classify_status(
                    device.get("avg_latency_ms"), float(device.get("packet_loss_pct", 0))
                )
            self.database.save_scan(self.network_info.subnet, devices, time.perf_counter() - started)
            self.after(0, self._scan_complete, devices)
        except (OSError, ValueError, RuntimeError) as exc:
            self.after(0, lambda: messagebox.showerror("Scan failed", str(exc)))
            self.after(0, lambda: self.status.set("Scan failed"))

    def _scan_complete(self, devices: list[dict[str, object]]) -> None:
        self.devices = devices
        if hasattr(self, "ping_combo"):
            self.ping_combo["values"] = [str(device.get("ip_address", "")) for device in devices]
        self._refresh_devices()
        self._refresh_security()
        if hasattr(self, "report_selector"):
            self.report_history = self.database.scan_history()
            self.report_selector["values"] = [
                f"{scan.get('timestamp', 'Unknown')} - {scan.get('subnet', 'Unknown')}"
                for scan in self.report_history
            ]
            if self.report_history:
                self.report_selector.current(0)
        self.status.set(f"Scan complete: {len(devices)} responding device(s)")

    def _ping_page(self) -> ttk.Frame:
        page = ttk.Frame(self.content)
        ttk.Label(page, text="Ping Test", font=("TkDefaultFont", 18, "bold")).pack(anchor=tk.W)
        self.ping_ip = tk.StringVar()
        self.ping_count = tk.IntVar(value=4)
        ttk.Label(page, text="IP address").pack(anchor=tk.W, pady=(16, 2))
        self.ping_combo = ttk.Combobox(page, textvariable=self.ping_ip)
        self.ping_combo.pack(anchor=tk.W)
        ttk.Label(page, text="Ping count").pack(anchor=tk.W, pady=(8, 2))
        ttk.Spinbox(page, from_=1, to=20, textvariable=self.ping_count, width=6).pack(anchor=tk.W)
        ttk.Button(page, text="Run Ping Test", command=self.start_ping).pack(anchor=tk.W, pady=10)
        self.ping_result = tk.StringVar(value="No ping test run.")
        ttk.Label(page, textvariable=self.ping_result).pack(anchor=tk.W)
        return page

    def start_ping(self) -> None:
        address = self.ping_ip.get().strip()
        self.status.set("Running ping test...")
        threading.Thread(target=self._ping_worker, args=(address, self.ping_count.get()), daemon=True).start()

    def _ping_worker(self, address: str, count: int) -> None:
        try:
            result = ping_metrics(address, count)
            self.after(0, lambda: self.ping_result.set(
                f"Average: {result['avg_latency_ms'] or '—'} ms | Max: {result['max_latency_ms'] or '—'} ms | "
                f"Loss: {result['packet_loss_pct']}% | {result['status']}"
            ))
        except (OSError, ValueError, RuntimeError) as exc:
            self.after(0, lambda: self.ping_result.set(f"Ping error: {exc}"))
        self.after(0, lambda: self.status.set("Ready"))

    def start_port_scan(self) -> None:
        selection = self.device_table.selection()
        if not selection:
            messagebox.showinfo("Select a device", "Select a device row first.")
            return
        address = self.device_table.item(selection[0], "values")[1]
        self.status.set(f"Scanning ports on {address}...")
        threading.Thread(target=self._port_worker, args=(address,), daemon=True).start()

    def _port_worker(self, address: str) -> None:
        try:
            ports = scan_ports(address)
            for device in self.devices:
                if device.get("ip_address") == address:
                    device["open_ports"] = ports
            self.after(0, self._refresh_devices)
            self.after(0, lambda: self.status.set(f"Open ports on {address}: {ports or 'none'}"))
        except (OSError, ValueError, RuntimeError) as exc:
            self.after(0, lambda: self.status.set(f"Port scan failed: {exc}"))

    def _reports_page(self) -> ttk.Frame:
        page = ttk.Frame(self.content)
        ttk.Label(page, text="Reports", font=("TkDefaultFont", 18, "bold")).pack(anchor=tk.W)
        ttk.Label(page, text="Scan history").pack(anchor=tk.W, pady=(16, 2))
        self.report_history = self.database.scan_history()
        self.report_selector = ttk.Combobox(
            page,
            state="readonly",
            values=[
                f"{scan.get('timestamp', 'Unknown')} - {scan.get('subnet', 'Unknown')}"
                for scan in self.report_history
            ],
        )
        self.report_selector.pack(anchor=tk.W)
        if self.report_history:
            self.report_selector.current(0)
        ttk.Button(page, text="Export HTML Report", command=self.export_report).pack(anchor=tk.W, pady=12)
        return page

    def export_report(self) -> None:
        destination = filedialog.asksaveasfilename(defaultextension=".html", filetypes=[("HTML", "*.html")])
        if not destination:
            return
        selected = self.report_selector.current() if hasattr(self, "report_selector") else -1
        scan = self.report_history[selected] if selected >= 0 else None
        devices = scan["devices"] if scan else self.devices
        stats = calculate_statistics(devices)
        generate_html_report(
            devices, destination,
            network_info=self.network_info.__dict__,
            ping_results=stats,
            recommendations=security_recommendations(devices),
            scan_metadata=scan or {},
        )
        self.status.set(f"Report exported: {destination}")

    def _security_page(self) -> ttk.Frame:
        page = ttk.Frame(self.content)
        ttk.Label(page, text="Security", font=("TkDefaultFont", 18, "bold")).pack(anchor=tk.W)
        self.security_text = tk.Text(page, height=20, state=tk.DISABLED, wrap=tk.WORD)
        self.security_text.pack(fill=tk.BOTH, expand=True, pady=10)
        self._refresh_security()
        return page

    def _refresh_security(self) -> None:
        if not hasattr(self, "security_text"):
            return
        self.security_text.configure(state=tk.NORMAL)
        self.security_text.delete("1.0", tk.END)
        self.security_text.insert("1.0", "\n".join(f"• {item}" for item in security_recommendations(self.devices)))
        self.security_text.configure(state=tk.DISABLED)
