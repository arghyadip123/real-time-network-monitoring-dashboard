import queue
import threading
import time
from collections import deque
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from monitoring.logger import AppLogger
from monitoring.network_info import get_network_info
from monitoring.packet_loss import analyze_packet_loss
from monitoring.speed_monitor import SpeedTestMonitor
from monitoring.traffic_monitor import TrafficMonitor
from scanner.device_scanner import scan_devices
from utils.alert_manager import AlertManager
from utils.app_assets import create_tk_icon
from utils.tray import SystemTrayManager


COLORS = {
    "bg": "#0F172A",
    "panel": "#172033",
    "panel_2": "#1F2A44",
    "panel_3": "#24324F",
    "border": "#334155",
    "text": "#F8FAFC",
    "muted": "#94A3B8",
    "green": "#22C55E",
    "yellow": "#FACC15",
    "red": "#EF4444",
    "blue": "#38BDF8",
    "purple": "#A78BFA",
    "orange": "#FB923C",
}

HISTORY_LIMIT = 30
NETWORK_INTERVAL = 10
TRAFFIC_INTERVAL = 2
PACKET_INTERVAL = 8
SPEED_INTERVAL = 120
DEVICE_SCAN_INTERVAL = 180
HIGH_PING_MS = 150
WINDOW_WIDTH = 1480
WINDOW_HEIGHT = 1040
MIN_WINDOW_WIDTH = 1280
MIN_WINDOW_HEIGHT = 900
CARD_PAD_X = 22
CARD_PAD_Y = 14
ROW_PAD_Y = 5
SCROLL_UNITS = 3


class NetworkMonitorApp:
    """Main Tkinter desktop dashboard."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("Real-Time Network Monitoring & Packet Loss Analyzer")
        self.root.configure(bg=COLORS["bg"])
        self._configure_window_bounds()
        self.app_icon = create_tk_icon(self.root)

        self.queue = queue.Queue()
        self.stop_event = threading.Event()
        self.monitoring = False
        self.closing = False
        self.speed_lock = threading.Lock()
        self.scan_lock = threading.Lock()
        self.chart_redraw_pending = False
        self.last_traffic_log_time = 0

        self.logger = AppLogger()
        self.traffic_monitor = TrafficMonitor()
        self.speed_monitor = SpeedTestMonitor()
        self.alert_manager = AlertManager(lambda alert: self.queue.put(("alert", alert)))
        self.tray_manager = SystemTrayManager(
            lambda: self.queue.put(("show_window", None)),
            lambda: self.queue.put(("shutdown", None)),
        )

        self.value_labels = {}
        self.indicator_labels = {}

        self.speed_download_history = deque(maxlen=HISTORY_LIMIT)
        self.speed_upload_history = deque(maxlen=HISTORY_LIMIT)
        self.packet_loss_history = deque(maxlen=HISTORY_LIMIT)
        self.traffic_upload_history = deque(maxlen=HISTORY_LIMIT)
        self.traffic_download_history = deque(maxlen=HISTORY_LIMIT)

        self._configure_styles()
        self.splash = self._create_splash()
        self._build_layout()

        self.tray_available = self.tray_manager.start()
        if self.tray_available:
            self.tray_button.configure(state=tk.NORMAL)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(250, self._process_queue)
        self.root.after(1100, self._finish_splash)

    def run(self):
        self.root.mainloop()

    def _configure_window_bounds(self):
        """Open at a comfortable size without exceeding the visible screen."""
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        safe_width = max(screen_width - 70, 600)
        safe_height = max(screen_height - 110, 500)
        window_width = max(min(WINDOW_WIDTH, safe_width), min(1100, safe_width))
        window_height = max(min(WINDOW_HEIGHT, safe_height), min(720, safe_height))
        x_position = max((screen_width - window_width) // 2, 0)
        y_position = max((screen_height - window_height) // 3, 0)

        self.root.geometry(f"{window_width}x{window_height}+{x_position}+{y_position}")
        self.root.minsize(
            min(MIN_WINDOW_WIDTH, window_width),
            min(MIN_WINDOW_HEIGHT, window_height),
        )

    def _configure_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background=COLORS["panel"],
            fieldbackground=COLORS["panel"],
            foreground=COLORS["text"],
            rowheight=30,
            bordercolor=COLORS["border"],
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview.Heading",
            background=COLORS["panel_2"],
            foreground=COLORS["text"],
            relief="flat",
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Treeview", background=[("selected", COLORS["blue"])])
        style.configure("Dashboard.Horizontal.TProgressbar", troughcolor=COLORS["panel"], background=COLORS["blue"])

    def _create_splash(self):
        splash = tk.Toplevel(self.root)
        splash.title("Loading")
        splash.configure(bg=COLORS["bg"])
        splash.resizable(False, False)
        splash.overrideredirect(True)

        width, height = 520, 260
        screen_width = splash.winfo_screenwidth()
        screen_height = splash.winfo_screenheight()
        x = int((screen_width - width) / 2)
        y = int((screen_height - height) / 2)
        splash.geometry(f"{width}x{height}+{x}+{y}")

        panel = tk.Frame(splash, bg=COLORS["panel"], highlightbackground=COLORS["border"], highlightthickness=1)
        panel.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)

        tk.Label(
            panel,
            text="Network Monitoring Analyzer",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=("Segoe UI", 22, "bold"),
        ).pack(pady=(34, 8))
        tk.Label(
            panel,
            text="Preparing dashboard, scanners, charts, and alert services",
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
        ).pack()

        progress = ttk.Progressbar(panel, mode="indeterminate", style="Dashboard.Horizontal.TProgressbar")
        progress.pack(fill=tk.X, padx=44, pady=(34, 0))
        progress.start(12)
        self.splash_progress = progress
        return splash

    def _finish_splash(self):
        try:
            self.splash_progress.stop()
            self.splash.destroy()
        except tk.TclError:
            pass

        self.root.deiconify()
        self.root.lift()
        self.root.after_idle(self._reset_scroll_position)

    def _build_layout(self):
        fixed_header = tk.Frame(self.root, bg=COLORS["bg"])
        fixed_header.pack(side=tk.TOP, fill=tk.X)

        self._build_header(fixed_header)
        self._build_status_strip(fixed_header)

        fixed_footer = tk.Frame(self.root, bg=COLORS["bg"])
        fixed_footer.pack(side=tk.BOTTOM, fill=tk.X)
        self._build_footer(fixed_footer)

        scroll_host = tk.Frame(self.root, bg=COLORS["bg"])
        scroll_host.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.scroll_canvas = tk.Canvas(scroll_host, bg=COLORS["bg"], highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(scroll_host, orient=tk.VERTICAL, command=self.scroll_canvas.yview)
        self.scroll_canvas.configure(yscrollcommand=self.scrollbar.set)

        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.scroll_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scroll_body = tk.Frame(self.scroll_canvas, bg=COLORS["bg"])
        self.scroll_window = self.scroll_canvas.create_window((0, 0), window=scroll_body, anchor="nw")
        scroll_body.pack_propagate(True)
        scroll_body.bind("<Configure>", self._update_scroll_region)
        self.scroll_canvas.bind("<Configure>", self._resize_scroll_window)
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)
        self.root.bind_all("<Button-4>", self._on_mousewheel)
        self.root.bind_all("<Button-5>", self._on_mousewheel)

        scroll_body.grid_columnconfigure(0, weight=1)

        self._build_main_content(scroll_body)
        self._reset_scroll_position()

    def _update_scroll_region(self, event=None):
        self.scroll_canvas.configure(scrollregion=self.scroll_canvas.bbox("all"))

    def _resize_scroll_window(self, event):
        self.scroll_canvas.itemconfigure(self.scroll_window, width=event.width)

    def _reset_scroll_position(self):
        if hasattr(self, "scroll_canvas"):
            self.root.update_idletasks()
            self.scroll_canvas.configure(scrollregion=self.scroll_canvas.bbox("all"))
            self.scroll_canvas.yview_moveto(0)

    def _on_mousewheel(self, event):
        if self._event_inside_device_table(event):
            return

        if getattr(event, "num", None) == 4:
            direction = -SCROLL_UNITS
        elif getattr(event, "num", None) == 5:
            direction = SCROLL_UNITS
        else:
            direction = -int(event.delta / 120) * SCROLL_UNITS

        self.scroll_canvas.yview_scroll(direction, "units")

    def _event_inside_device_table(self, event):
        widget = event.widget
        while widget is not None:
            if getattr(self, "device_table", None) is widget:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _build_header(self, parent):
        header = tk.Frame(parent, bg=COLORS["bg"])
        header.pack(fill=tk.X, padx=22, pady=(20, 0))
        header.columnconfigure(0, weight=1)
        header.columnconfigure(1, weight=0)

        title_box = tk.Frame(header, bg=COLORS["bg"])
        title_box.grid(row=0, column=0, sticky="ew", padx=(0, 18))

        tk.Label(
            title_box,
            text="Real-Time Network Monitoring & Packet Loss Analyzer",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=("Segoe UI", 22, "bold"),
            anchor="w",
            justify=tk.LEFT,
        ).pack(anchor="w", fill=tk.X)
        tk.Label(
            title_box,
            text="Desktop-grade visibility for speed, packet loss, live traffic, and LAN devices",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
            anchor="w",
            justify=tk.LEFT,
        ).pack(anchor="w", fill=tk.X, pady=(4, 0))

        controls = tk.Frame(header, bg=COLORS["bg"])
        controls.grid(row=0, column=1, sticky="e")
        self.start_button = self._button(controls, "Start Monitoring", self.start_monitoring, COLORS["green"])
        self.stop_button = self._button(controls, "Stop Monitoring", self.stop_monitoring, COLORS["red"])
        self.refresh_button = self._button(controls, "Refresh", self.refresh_dashboard, COLORS["blue"])
        self.export_button = self._button(controls, "Export Logs", self.export_logs, COLORS["purple"])
        self.tray_button = self._button(controls, "Tray", self.hide_to_tray, COLORS["orange"])
        self.about_button = self._button(controls, "About", self.show_about, COLORS["panel_3"], fg=COLORS["text"])
        self.stop_button.configure(state=tk.DISABLED)
        self.tray_button.configure(state=tk.DISABLED)

    def _build_status_strip(self, parent):
        strip = tk.Frame(parent, bg=COLORS["bg"])
        strip.pack(fill=tk.X, padx=22, pady=(14, 0))

        self.status_chip = self._status_pill(strip, "Stopped", COLORS["muted"])
        self.status_chip.pack(side=tk.LEFT)

        self.health_chip = self._status_pill(strip, "Health: Waiting", COLORS["muted"])
        self.health_chip.pack(side=tk.LEFT, padx=(10, 0))

        self.last_update_label = tk.Label(
            strip,
            text="Last update: waiting",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
        )
        self.last_update_label.pack(side=tk.LEFT, padx=(12, 0))

        legend = tk.Frame(strip, bg=COLORS["bg"])
        legend.pack(side=tk.RIGHT)
        self._legend_item(legend, "Good", COLORS["green"]).pack(side=tk.LEFT, padx=(0, 8))
        self._legend_item(legend, "Warning", COLORS["yellow"]).pack(side=tk.LEFT, padx=(0, 8))
        self._legend_item(legend, "Critical", COLORS["red"]).pack(side=tk.LEFT)

    def _build_main_content(self, parent):
        content = tk.Frame(parent, bg=COLORS["bg"])
        content.pack(fill=tk.BOTH, expand=True, padx=22, pady=(16, 0))
        content.columnconfigure(0, weight=5, minsize=720)
        content.columnconfigure(1, weight=4, minsize=420)
        content.rowconfigure(0, weight=4, minsize=470)
        content.rowconfigure(1, weight=3, minsize=290)

        metrics = tk.Frame(content, bg=COLORS["bg"])
        metrics.grid(row=0, column=0, sticky="nsew", padx=(0, 12), pady=(0, 12))
        for column in range(2):
            metrics.columnconfigure(column, weight=1, uniform="metric", minsize=340)
        for row in range(2):
            metrics.rowconfigure(row, weight=1, uniform="metric", minsize=235)

        self._metric_card(
            metrics,
            "Network Information",
            [
                ("ip_address", "Current IP Address", "Waiting"),
                ("host_name", "Host Name", "Waiting"),
                ("network_status", "Network Status", "Stopped"),
                ("network_name", "Connected Network Name", "Waiting"),
            ],
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 8))

        self._metric_card(
            metrics,
            "Internet Speed Monitor",
            [
                ("download_speed", "Download Speed", "0.00 Mbps"),
                ("upload_speed", "Upload Speed", "0.00 Mbps"),
                ("speed_ping", "Ping", "Waiting"),
                ("speed_status", "Speed Test", "Not started"),
            ],
        ).grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 8))

        self._metric_card(
            metrics,
            "Packet Loss Analyzer",
            [
                ("packet_target", "Target", "8.8.8.8"),
                ("packet_loss", "Packet Loss", "0.00%"),
                ("packet_ping", "Average Ping", "Waiting"),
                ("packet_quality", "Quality", "Waiting"),
            ],
        ).grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=(8, 0))

        self._metric_card(
            metrics,
            "Live Traffic Monitor",
            [
                ("bytes_sent", "Bytes Sent", "0 B"),
                ("bytes_received", "Bytes Received", "0 B"),
                ("upload_usage", "Upload Usage", "0 B/s"),
                ("download_usage", "Download Usage", "0 B/s"),
            ],
        ).grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=(8, 0))

        graphs_card, graphs_body = self._card(content, "Real-Time Graphs")
        graphs_card.grid(row=0, column=1, rowspan=2, sticky="nsew")
        self._build_charts(graphs_body)

        devices_card, devices_body = self._card(content, "Device Scanner")
        devices_card.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        self._build_device_table(devices_body)

    def _build_footer(self, parent):
        footer = tk.Frame(parent, bg=COLORS["bg"])
        footer.pack(fill=tk.X, padx=22, pady=(12, 14))
        tk.Label(
            footer,
            text="Developed by Arghyadip Ghosh",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10, "bold"),
        ).pack(side=tk.RIGHT)

    def _button(self, parent, text, command, color, fg="#0B1120"):
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=color,
            fg=fg,
            activebackground=color,
            activeforeground=fg,
            disabledforeground=COLORS["muted"],
            relief=tk.FLAT,
            bd=0,
            padx=12,
            pady=9,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )
        button.pack(side=tk.LEFT, padx=(6, 0))
        return button

    def _status_pill(self, parent, text, color):
        return tk.Label(
            parent,
            text=text,
            bg=COLORS["panel"],
            fg=color,
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=7,
        )

    def _legend_item(self, parent, text, color):
        item = tk.Frame(parent, bg=COLORS["bg"])
        swatch = tk.Label(item, bg=color, width=2, height=1)
        swatch.pack(side=tk.LEFT, padx=(0, 5))
        tk.Label(item, text=text, bg=COLORS["bg"], fg=COLORS["muted"], font=("Segoe UI", 9)).pack(side=tk.LEFT)
        return item

    def _card(self, parent, title):
        outer = tk.Frame(
            parent,
            bg=COLORS["panel"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            bd=0,
        )
        tk.Label(
            outer,
            text=title,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=("Segoe UI", 13, "bold"),
            anchor="w",
            justify=tk.LEFT,
        ).pack(anchor="w", fill=tk.X, padx=CARD_PAD_X, pady=(CARD_PAD_Y, 8))
        body = tk.Frame(outer, bg=COLORS["panel"])
        body.pack(fill=tk.BOTH, expand=True, padx=CARD_PAD_X, pady=(0, CARD_PAD_Y))
        return outer, body

    def _metric_card(self, parent, title, rows):
        outer, body = self._card(parent, title)
        body.columnconfigure(0, weight=0, minsize=18)
        body.columnconfigure(1, weight=2, minsize=135)
        body.columnconfigure(2, weight=3, minsize=150)

        for row_index, (key, label_text, default) in enumerate(rows):
            body.rowconfigure(row_index, weight=1, minsize=32)

            indicator = tk.Frame(body, bg=COLORS["muted"], width=11, height=11)
            indicator.grid(row=row_index, column=0, sticky="nw", pady=ROW_PAD_Y + 4, padx=(0, 12))

            label = tk.Label(
                body,
                text=label_text,
                bg=COLORS["panel"],
                fg=COLORS["muted"],
                font=("Segoe UI", 10),
                anchor="w",
                justify=tk.LEFT,
                wraplength=210,
            )
            label.grid(row=row_index, column=1, sticky="nsew", pady=ROW_PAD_Y, padx=(0, 12))

            value = tk.Label(
                body,
                text=default,
                bg=COLORS["panel"],
                fg=COLORS["text"],
                font=("Segoe UI", 11, "bold"),
                anchor="e",
                justify=tk.RIGHT,
                wraplength=190,
            )
            value.grid(row=row_index, column=2, sticky="nsew", pady=ROW_PAD_Y, padx=(8, 0))
            body.bind(
                "<Configure>",
                lambda event, left=label, right=value: self._resize_metric_text(event, left, right),
                add="+",
            )

            self.value_labels[key] = value
            self.indicator_labels[key] = indicator
        return outer

    def _resize_metric_text(self, event, left_label, right_label):
        available_width = max(event.width - 52, 220)
        left_label.configure(wraplength=max(135, int(available_width * 0.42)))
        right_label.configure(wraplength=max(150, int(available_width * 0.50)))

    def _build_device_table(self, parent):
        columns = ("ip", "name", "mac", "status")
        self.device_table = ttk.Treeview(parent, columns=columns, show="headings")
        headings = {
            "ip": "Device IP",
            "name": "Host Name",
            "mac": "MAC Address",
            "status": "Online Status",
        }
        widths = {"ip": 140, "name": 220, "mac": 220, "status": 125}
        for column in columns:
            self.device_table.heading(column, text=headings[column])
            self.device_table.column(column, width=widths[column], anchor=tk.W, stretch=True)

        self.device_table.tag_configure("online", foreground=COLORS["green"])
        self.device_table.bind("<Configure>", self._resize_device_columns)
        scrollbar = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=self.device_table.yview)
        self.device_table.configure(yscrollcommand=scrollbar.set)
        self.device_table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def _resize_device_columns(self, event=None):
        table_width = max(self.device_table.winfo_width() - 24, 650)
        column_sizes = {
            "ip": int(table_width * 0.18),
            "name": int(table_width * 0.30),
            "mac": int(table_width * 0.32),
            "status": int(table_width * 0.20),
        }
        minimum_sizes = {"ip": 115, "name": 170, "mac": 220, "status": 120}

        for column, width in column_sizes.items():
            self.device_table.column(column, width=max(width, minimum_sizes[column]), stretch=True)

    def _build_charts(self, parent):
        self.figure = Figure(figsize=(6.0, 6.35), dpi=100, facecolor=COLORS["panel"])
        self.speed_axis = self.figure.add_subplot(311)
        self.loss_axis = self.figure.add_subplot(312)
        self.traffic_axis = self.figure.add_subplot(313)

        self._style_axis(self.speed_axis, "Internet Speed History", "Mbps")
        self._style_axis(self.loss_axis, "Packet Loss History", "Loss %")
        self._style_axis(self.traffic_axis, "Traffic Usage History", "KB/s")

        self.speed_download_line, = self.speed_axis.plot([], [], color=COLORS["blue"], linewidth=2.2, label="Download")
        self.speed_upload_line, = self.speed_axis.plot([], [], color=COLORS["purple"], linewidth=2.2, label="Upload")
        self.loss_line, = self.loss_axis.plot([], [], color=COLORS["yellow"], linewidth=2.2, label="Packet Loss")
        self.loss_axis.axhline(10, color=COLORS["red"], linestyle="--", linewidth=1.3, label="10% Alert")
        self.traffic_download_line, = self.traffic_axis.plot([], [], color=COLORS["blue"], linewidth=2.2, label="Download")
        self.traffic_upload_line, = self.traffic_axis.plot([], [], color=COLORS["purple"], linewidth=2.2, label="Upload")

        for axis in (self.speed_axis, self.loss_axis, self.traffic_axis):
            legend = axis.legend(
                facecolor=COLORS["panel"],
                edgecolor=COLORS["border"],
                fontsize=8,
                loc="upper left",
            )
            for text in legend.get_texts():
                text.set_color(COLORS["text"])

        self.figure.subplots_adjust(left=0.15, right=0.96, top=0.94, bottom=0.08, hspace=0.78)
        self.canvas = FigureCanvasTkAgg(self.figure, master=parent)
        canvas_widget = self.canvas.get_tk_widget()
        canvas_widget.configure(bg=COLORS["panel"], highlightthickness=0)
        canvas_widget.pack(fill=tk.BOTH, expand=True)
        self.canvas.draw_idle()

    def start_monitoring(self):
        if self.monitoring:
            return

        self.monitoring = True
        self.stop_event.clear()
        self.traffic_monitor = TrafficMonitor()
        self.status_chip.configure(text="Monitoring", fg=COLORS["green"])
        self.health_chip.configure(text="Health: Good", fg=COLORS["green"])
        self.start_button.configure(state=tk.DISABLED)
        self.stop_button.configure(state=tk.NORMAL)
        self.logger.write("app", "Monitoring started")

        self._start_thread(self._network_info_loop)
        self._start_thread(self._traffic_loop)
        self._start_thread(self._packet_loss_loop)
        self._start_thread(self._speed_test_loop)
        self._start_thread(self._device_scan_loop)

    def stop_monitoring(self):
        if not self.monitoring:
            return

        self.monitoring = False
        self.stop_event.set()
        self.status_chip.configure(text="Stopped", fg=COLORS["muted"])
        self.health_chip.configure(text="Health: Waiting", fg=COLORS["muted"])
        self.start_button.configure(state=tk.NORMAL)
        self.stop_button.configure(state=tk.DISABLED)
        self.logger.write("app", "Monitoring stopped")

    def refresh_dashboard(self):
        self._set_value("speed_status", "Refreshing", COLORS["yellow"])
        self._set_indicator("speed_status", COLORS["yellow"])
        self._start_thread(self._refresh_worker)

    def export_logs(self):
        default_name = f"network_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        destination = filedialog.asksaveasfilename(
            title="Export Logs",
            defaultextension=".zip",
            initialfile=default_name,
            filetypes=[("Zip archive", "*.zip")],
        )
        if not destination:
            return

        try:
            path = self.logger.export_logs(destination)
            self._show_toast(
                {
                    "title": "Logs Exported",
                    "message": f"Logs exported to:\n{path}",
                    "severity": "good",
                }
            )
        except OSError as exc:
            messagebox.showerror("Export Failed", str(exc))

    def hide_to_tray(self):
        if self.tray_available:
            self.root.withdraw()
        else:
            self._show_toast(
                {
                    "title": "System Tray Unavailable",
                    "message": "Install pystray and Pillow to enable tray support.",
                    "severity": "warning",
                }
            )

    def show_about(self):
        about = tk.Toplevel(self.root)
        about.title("About")
        about.configure(bg=COLORS["panel"])
        about.geometry("460x300")
        about.resizable(False, False)
        about.transient(self.root)

        tk.Label(
            about,
            text="Real-Time Network Monitoring & Packet Loss Analyzer",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=("Segoe UI", 15, "bold"),
            wraplength=400,
            justify=tk.LEFT,
        ).pack(anchor="w", padx=22, pady=(22, 8))
        tk.Label(
            about,
            text=(
                "A local Python desktop tool for internet speed monitoring, "
                "packet loss analysis, LAN device discovery, traffic trends, "
                "daily logs, and alerting."
            ),
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
            wraplength=400,
            justify=tk.LEFT,
        ).pack(anchor="w", padx=22)
        tk.Label(
            about,
            text="Developed by Arghyadip Ghosh",
            bg=COLORS["panel"],
            fg=COLORS["blue"],
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=22, pady=(22, 0))
        tk.Button(
            about,
            text="Close",
            command=about.destroy,
            bg=COLORS["blue"],
            fg="#0B1120",
            relief=tk.FLAT,
            padx=18,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="e", padx=22, pady=(28, 0))

    def _network_info_loop(self):
        while not self.stop_event.is_set():
            self._safe_queue("network_info", get_network_info)
            self._wait_or_stop(NETWORK_INTERVAL)

    def _traffic_loop(self):
        while not self.stop_event.is_set():
            self._safe_queue("traffic", self.traffic_monitor.get_traffic)
            self._wait_or_stop(TRAFFIC_INTERVAL)

    def _packet_loss_loop(self):
        while not self.stop_event.is_set():
            self._safe_queue("packet_loss", analyze_packet_loss)
            self._wait_or_stop(PACKET_INTERVAL)

    def _speed_test_loop(self):
        while not self.stop_event.is_set():
            self._run_speed_test_locked(force=False)
            self._wait_or_stop(SPEED_INTERVAL)

    def _device_scan_loop(self):
        while not self.stop_event.is_set():
            self._start_device_scan()
            self._wait_or_stop(DEVICE_SCAN_INTERVAL)

    def _refresh_worker(self):
        self._safe_queue("network_info", get_network_info)
        self._safe_queue("packet_loss", analyze_packet_loss)
        self._run_speed_test_locked(force=True)
        self._start_device_scan()

    def _start_device_scan(self):
        if not self.scan_lock.acquire(blocking=False):
            return
        self.queue.put(("devices_loading", None))
        self._start_thread(self._device_scan_worker)

    def _device_scan_worker(self):
        try:
            devices = scan_devices()
            self.queue.put(("devices", devices))
        except Exception as exc:
            self.queue.put(("error", f"Device scan failed: {exc}"))
            self.logger.write("device", f"Device scan failed: {exc}")
        finally:
            self.scan_lock.release()

    def _run_speed_test_locked(self, force=False):
        if not self.speed_lock.acquire(blocking=False):
            return
        try:
            self.queue.put(("speed_status", "Running speed test..."))
            result = self.speed_monitor.run(force=force)
            self.queue.put(("speed", result))
        except Exception as exc:
            self.queue.put(("error", f"Speed test failed: {exc}"))
        finally:
            self.speed_lock.release()

    def _safe_queue(self, event_name, function):
        try:
            self.queue.put((event_name, function()))
        except Exception as exc:
            self.queue.put(("error", f"{event_name} failed: {exc}"))

    def _start_thread(self, target):
        thread = threading.Thread(target=target, daemon=True)
        thread.start()

    def _wait_or_stop(self, seconds):
        self.stop_event.wait(seconds)

    def _process_queue(self):
        while True:
            try:
                event_name, payload = self.queue.get_nowait()
            except queue.Empty:
                break

            if event_name == "network_info":
                self._update_network_info(payload)
            elif event_name == "traffic":
                self._update_traffic(payload)
            elif event_name == "packet_loss":
                self._update_packet_loss(payload)
            elif event_name == "speed":
                self._update_speed(payload)
            elif event_name == "devices":
                self._update_devices(payload)
            elif event_name == "devices_loading":
                self._show_devices_loading()
            elif event_name == "speed_status":
                self._set_value("speed_status", payload, COLORS["yellow"])
                self._set_indicator("speed_status", COLORS["yellow"])
            elif event_name == "alert":
                self._show_toast(payload)
            elif event_name == "show_window":
                self._show_window()
            elif event_name == "shutdown":
                self._on_close()
            elif event_name == "error":
                self.status_chip.configure(text="Warning", fg=COLORS["yellow"])
                self.logger.write("app", payload)

        if not self.closing:
            self.root.after(250, self._process_queue)

    def _update_network_info(self, data):
        self._set_value("ip_address", data["ip_address"], COLORS["text"])
        self._set_value("host_name", data["host_name"], COLORS["text"])
        self._set_value("network_name", data["network_name"], COLORS["text"])

        status_color = COLORS["green"] if data["connected"] else COLORS["red"]
        self._set_value("network_status", data["network_status"], status_color)
        self._set_indicator("network_status", status_color)
        self._update_timestamp()

        if not data["connected"]:
            self._set_health("Critical", COLORS["red"])
            self.alert_manager.notify(
                "internet_disconnected",
                "Internet Disconnected",
                "The monitor cannot reach the internet right now.",
                severity="critical",
                cooldown=60,
            )

    def _update_speed(self, data):
        if data["error"]:
            self._set_value("speed_status", "Failed", COLORS["red"])
            self._set_indicator("speed_status", COLORS["red"])
            self.logger.write("speed", f"Speed test failed: {data['error']}")
            return

        cached_text = "Cached" if data.get("cached") else "Updated"
        ping_color = COLORS["red"] if data["ping_ms"] and data["ping_ms"] > HIGH_PING_MS else COLORS["green"]

        self._set_value("download_speed", f"{data['download_mbps']:.2f} Mbps", COLORS["blue"])
        self._set_value("upload_speed", f"{data['upload_mbps']:.2f} Mbps", COLORS["purple"])
        self._set_value("speed_ping", f"{data['ping_ms']:.2f} ms", ping_color)
        self._set_value("speed_status", cached_text, COLORS["green"])
        self._set_indicator("speed_status", COLORS["green"])
        self._set_indicator("speed_ping", ping_color)

        if not data.get("cached"):
            self.speed_download_history.append(data["download_mbps"])
            self.speed_upload_history.append(data["upload_mbps"])
            self.logger.write(
                "speed",
                (
                    f"Download={data['download_mbps']:.2f} Mbps, "
                    f"Upload={data['upload_mbps']:.2f} Mbps, Ping={data['ping_ms']:.2f} ms"
                ),
            )
            self._schedule_chart_redraw()

        self._update_timestamp()

        if data["ping_ms"] and data["ping_ms"] > HIGH_PING_MS:
            self._set_health("Warning", COLORS["yellow"])
            self.alert_manager.notify(
                "high_speed_ping",
                "High Ping",
                f"Internet speed test ping is {data['ping_ms']:.2f} ms.",
                severity="warning",
                cooldown=60,
            )

    def _update_packet_loss(self, data):
        ping_text = "Timeout" if data["average_ping"] is None else f"{data['average_ping']:.2f} ms"
        quality_color = self._quality_color(data["quality"])

        self._set_value("packet_target", data["target"], COLORS["text"])
        self._set_value("packet_loss", f"{data['loss_percent']:.2f}%", quality_color)
        self._set_value("packet_ping", ping_text, COLORS["text"])
        self._set_value("packet_quality", data["quality"], quality_color)
        self._set_indicator("packet_loss", quality_color)
        self._set_indicator("packet_quality", quality_color)

        self.packet_loss_history.append(data["loss_percent"])
        self.logger.write(
            "packet_loss",
            (
                f"Target={data['target']}, Sent={data['sent']}, Received={data['received']}, "
                f"Lost={data['lost']}, Loss={data['loss_percent']:.2f}%, Ping={ping_text}, "
                f"Quality={data['quality']}"
            ),
        )
        self._schedule_chart_redraw()
        self._update_timestamp()

        if data["quality"] == "Critical":
            self._set_health("Critical", COLORS["red"])
        elif data["quality"] == "Warning":
            self._set_health("Warning", COLORS["yellow"])
        else:
            self._set_health("Good", COLORS["green"])

        if data["loss_percent"] > 10:
            self.alert_manager.notify(
                "packet_loss",
                "Critical Packet Loss",
                f"Packet loss is {data['loss_percent']:.2f}%, which is above 10%.",
                severity="critical",
                cooldown=60,
            )
        if data["average_ping"] and data["average_ping"] > HIGH_PING_MS:
            self.alert_manager.notify(
                "high_packet_ping",
                "High Ping",
                f"Packet ping is {data['average_ping']:.2f} ms.",
                severity="warning",
                cooldown=60,
            )

    def _update_traffic(self, data):
        self._set_value("bytes_sent", data["bytes_sent_text"], COLORS["text"])
        self._set_value("bytes_received", data["bytes_received_text"], COLORS["text"])
        self._set_value("upload_usage", data["upload_usage"], COLORS["purple"])
        self._set_value("download_usage", data["download_usage"], COLORS["blue"])
        self._set_indicator("upload_usage", COLORS["purple"])
        self._set_indicator("download_usage", COLORS["blue"])

        self.traffic_upload_history.append(data["upload_rate_bps"] / 1024)
        self.traffic_download_history.append(data["download_rate_bps"] / 1024)
        self._schedule_chart_redraw()
        self._update_timestamp()

        now = time.time()
        if now - self.last_traffic_log_time >= 10:
            self.last_traffic_log_time = now
            self.logger.write(
                "traffic",
                (
                    f"Sent={data['bytes_sent_text']}, Received={data['bytes_received_text']}, "
                    f"Upload={data['upload_usage']} ({data['upload_trend']}), "
                    f"Download={data['download_usage']} ({data['download_trend']})"
                ),
            )

    def _update_devices(self, devices):
        self.device_table.delete(*self.device_table.get_children())
        for device in devices:
            self.device_table.insert(
                "",
                tk.END,
                values=(device["ip"], device["name"], device["mac"], device["status"]),
                tags=("online",),
            )
            self.logger.write(
                "device",
                f"IP={device['ip']}, Host={device['name']}, MAC={device['mac']}, Status={device['status']}",
            )

        if not devices:
            self.device_table.insert("", tk.END, values=("No active devices found", "-", "-", "-"))
        self._update_timestamp()

    def _show_devices_loading(self):
        self.device_table.delete(*self.device_table.get_children())
        self.device_table.insert("", tk.END, values=("Scanning LAN with ARP...", "-", "-", "-"))

    def _set_value(self, key, value, color=None):
        label = self.value_labels.get(key)
        if label:
            label.configure(text=value, fg=color or COLORS["text"])

    def _set_indicator(self, key, color):
        indicator = self.indicator_labels.get(key)
        if indicator:
            indicator.configure(bg=color)

    def _set_health(self, status, color):
        self.health_chip.configure(text=f"Health: {status}", fg=color)

    def _update_timestamp(self):
        self.last_update_label.configure(text=f"Last update: {datetime.now().strftime('%H:%M:%S')}")

    def _quality_color(self, quality):
        if quality in ("Excellent", "Good"):
            return COLORS["green"]
        if quality == "Warning":
            return COLORS["yellow"]
        return COLORS["red"]

    def _show_toast(self, alert):
        color = {
            "good": COLORS["green"],
            "warning": COLORS["yellow"],
            "critical": COLORS["red"],
        }.get(alert.get("severity"), COLORS["yellow"])

        toast = tk.Toplevel(self.root)
        toast.title(alert["title"])
        toast.configure(bg=COLORS["panel"])
        toast.resizable(False, False)
        toast.attributes("-topmost", True)

        width, height = 390, 150
        self.root.update_idletasks()
        root_x = self.root.winfo_x()
        root_y = self.root.winfo_y()
        root_w = self.root.winfo_width()
        root_h = self.root.winfo_height()
        x = root_x + max(root_w - width - 24, 20)
        y = root_y + max(root_h - height - 54, 20)
        toast.geometry(f"{width}x{height}+{x}+{y}")

        tk.Frame(toast, bg=color, width=6).pack(side=tk.LEFT, fill=tk.Y)
        body = tk.Frame(toast, bg=COLORS["panel"])
        body.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=16, pady=14)
        tk.Label(
            body,
            text=alert["title"],
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")
        tk.Label(
            body,
            text=alert["message"],
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
            wraplength=330,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(8, 0))
        tk.Button(
            body,
            text="Dismiss",
            command=toast.destroy,
            bg=color,
            fg="#0B1120",
            relief=tk.FLAT,
            padx=12,
            pady=5,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="e", pady=(12, 0))
        toast.after(8000, self._safe_destroy, toast)

    def _safe_destroy(self, window):
        try:
            window.destroy()
        except tk.TclError:
            pass

    def _style_axis(self, axis, title, ylabel):
        axis.set_facecolor(COLORS["panel"])
        axis.set_title(title, color=COLORS["text"], fontsize=10, pad=8)
        axis.set_ylabel(ylabel, color=COLORS["muted"], fontsize=8)
        axis.set_xlim(1, HISTORY_LIMIT)
        axis.set_ylim(0, 1)
        axis.tick_params(colors=COLORS["muted"], labelsize=8)
        axis.grid(True, color=COLORS["border"], alpha=0.45, linewidth=0.7)
        for spine in axis.spines.values():
            spine.set_color(COLORS["border"])

    def _schedule_chart_redraw(self):
        if self.chart_redraw_pending:
            return
        self.chart_redraw_pending = True
        self.root.after(700, self._redraw_charts)

    def _redraw_charts(self):
        self.chart_redraw_pending = False

        self._update_line_pair(
            self.speed_axis,
            self.speed_download_line,
            self.speed_download_history,
            self.speed_upload_line,
            self.speed_upload_history,
            minimum_top=5,
        )
        self._update_line_single(
            self.loss_axis,
            self.loss_line,
            self.packet_loss_history,
            minimum_top=15,
        )
        self._update_line_pair(
            self.traffic_axis,
            self.traffic_download_line,
            self.traffic_download_history,
            self.traffic_upload_line,
            self.traffic_upload_history,
            minimum_top=10,
        )

        self.figure.subplots_adjust(left=0.15, right=0.96, top=0.94, bottom=0.08, hspace=0.78)
        self.canvas.draw_idle()

    def _update_line_single(self, axis, line, values, minimum_top):
        x_values = list(range(1, len(values) + 1))
        y_values = list(values)
        line.set_data(x_values, y_values)
        self._autoscale_axis(axis, [y_values], minimum_top)

    def _update_line_pair(self, axis, first_line, first_values, second_line, second_values, minimum_top):
        first_x = list(range(1, len(first_values) + 1))
        second_x = list(range(1, len(second_values) + 1))
        first_line.set_data(first_x, list(first_values))
        second_line.set_data(second_x, list(second_values))
        self._autoscale_axis(axis, [list(first_values), list(second_values)], minimum_top)

    def _autoscale_axis(self, axis, value_groups, minimum_top):
        flat_values = [value for group in value_groups for value in group]
        top_value = max(flat_values + [minimum_top])
        axis.set_xlim(1, HISTORY_LIMIT)
        axis.set_ylim(0, top_value * 1.20 if top_value else minimum_top)

    def _show_window(self):
        self.root.deiconify()
        self.root.lift()

    def _on_close(self):
        if self.closing:
            return

        self.closing = True
        self.stop_monitoring()
        self.root.unbind_all("<MouseWheel>")
        self.root.unbind_all("<Button-4>")
        self.root.unbind_all("<Button-5>")
        self.alert_manager.stop()
        self.tray_manager.stop()
        self.logger.write("app", "Application closed")
        self.root.after(200, self.root.destroy)
