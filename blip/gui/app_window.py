"""Main Tkinter dashboard window."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from blip.core.scanner import get_local_network_info


class BlipApp(tk.Tk):
    """Simple starter dashboard for BLIP."""

    def __init__(self) -> None:
        super().__init__()
        self.title("BLIP Network Monitor")
        self.geometry("700x400")
        self.network_info = get_local_network_info()
        self._build_widgets()

    def _build_widgets(self) -> None:
        ttk.Label(self, text="BLIP Network Monitor", font=("TkDefaultFont", 16)).pack(
            pady=12
        )
        info = (
            f"IP: {self.network_info.ip_address}  "
            f"Subnet: {self.network_info.subnet}  "
            f"Interface: {self.network_info.interface}"
        )
        ttk.Label(self, text=info).pack(pady=4)
        ttk.Button(self, text="Start Scan", command=self.start_scan).pack(pady=8)
        self.device_table = ttk.Treeview(
            self, columns=("ip", "mac", "hostname", "latency"), show="headings"
        )
        for column in self.device_table["columns"]:
            self.device_table.heading(column, text=column.title())
        self.device_table.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
        self.status = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status, relief=tk.SUNKEN).pack(
            fill=tk.X, side=tk.BOTTOM
        )

    def start_scan(self) -> None:
        """Placeholder for the asynchronous network scan."""
        self.status.set("Scan functionality coming soon.")
