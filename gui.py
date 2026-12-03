"""macOS desktop interface for the Larne DVA slot checker."""

import json
import logging
import os
import queue
import tempfile
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

APP_DIR = Path(__file__).resolve().parent
os.chdir(APP_DIR)

logger = logging.getLogger("checker")

CONFIG_PATH = APP_DIR / "config.json"
EXAMPLE_CONFIG_PATH = APP_DIR / "config.example.json"
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def validate_config(config):
    """Raise ValueError with actionable messages when settings cannot run."""
    errors = []
    dva = config["dva_booking"]
    for key, label in (
        ("licence_number", "Driving licence number"),
        ("theory_cert_number", "Theory certificate number"),
        ("date_of_birth", "Date of birth"),
    ):
        if not str(dva.get(key, "")).strip() or str(dva[key]).startswith("YOUR_"):
            errors.append(f"{label} is required.")

    try:
        datetime.strptime(dva.get("date_of_birth", ""), "%d/%m/%Y")
    except (TypeError, ValueError):
        errors.append("Date of birth must use DD/MM/YYYY format.")

    if dva.get("preferred_centres") != ["LARNE"]:
        errors.append("This checker is configured for Larne Test Centre only.")
    if not str(dva.get("test_category", "")).strip():
        errors.append("Test category is required.")

    schedule = config["schedule"]
    try:
        interval = int(schedule["check_interval_minutes"])
        start_hour = int(schedule["start_hour"])
        end_hour = int(schedule["end_hour"])
        if interval < 5:
            errors.append("Check interval must be at least 5 minutes.")
        if not 0 <= start_hour <= 23 or not 1 <= end_hour <= 24 or start_hour >= end_hour:
            errors.append("Schedule hours must be valid and end after start.")
    except (KeyError, TypeError, ValueError):
        errors.append("Check interval and schedule hours must be whole numbers.")

    selected_days = schedule.get("days", [])
    if not selected_days or any(day not in DAYS for day in selected_days):
        errors.append("Select at least one valid day.")

    whatsapp = config.get("whatsapp", {})
    email = config.get("email", {})
    sms = config.get("sms", {})
    notifications = config.get("notifications", {})
    methods = [
        ("WhatsApp", whatsapp, ("account_sid", "auth_token", "from_number", "to_number")),
        ("Email", email, ("smtp_server", "smtp_port", "sender_email", "recipient_email", "sender_password")),
        ("SMS", sms, ("account_sid", "auth_token", "from_number", "to_number")),
    ]
    enabled = [notifications.get("desktop_alert", False)]
    for name, section, required_keys in methods:
        enabled.append(section.get("enabled", False))
        if section.get("enabled"):
            missing = [key for key in required_keys if not str(section.get(key, "")).strip()]
            if missing:
                errors.append(f"{name} is enabled but missing: {', '.join(missing)}.")

    if not any(enabled):
        errors.append("Enable at least one alert method.")

    if email.get("enabled"):
        try:
            port = int(email["smtp_port"])
            if not 1 <= port <= 65535:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            errors.append("Email SMTP port must be a number from 1 to 65535.")

    if errors:
        raise ValueError("\n".join(errors))


def save_config_file(config, path=CONFIG_PATH):
    """Write configuration atomically with owner-only permissions."""
    descriptor, temporary_path = tempfile.mkstemp(
        prefix=".config.json.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as config_file:
            json.dump(config, config_file, indent=2)
            config_file.write("\n")
        os.chmod(temporary_path, 0o600)
        os.replace(temporary_path, path)
    except Exception:
        try:
            os.unlink(temporary_path)
        except FileNotFoundError:
            pass
        raise


class QueueLogHandler(logging.Handler):
    def __init__(self, event_queue):
        super().__init__()
        self.event_queue = event_queue
        self.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))

    def emit(self, record):
        self.event_queue.put(("log", self.format(record)))


class CheckerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Larne Test Checker")
        self.root.geometry("900x820")
        self.root.minsize(780, 650)

        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.monitor_thread = None
        self.monitoring = False
        self.check_running = False
        self.secret_entries = []
        self.show_secrets = tk.BooleanVar(value=False)
        try:
            self.config = self._load_initial_config()
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Could not read settings",
                f"{CONFIG_PATH.name} could not be loaded:\n{error}\n\nOpening the example settings instead.",
                parent=self.root,
            )
            with EXAMPLE_CONFIG_PATH.open(encoding="utf-8") as config_file:
                self.config = json.load(config_file)
        self._create_variables()
        self._build_ui()

        self.log_handler = QueueLogHandler(self.events)
        logger.addHandler(self.log_handler)
        self.root.after(150, self._process_events)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _load_initial_config(self):
        source = CONFIG_PATH if CONFIG_PATH.exists() else EXAMPLE_CONFIG_PATH
        with source.open(encoding="utf-8") as config_file:
            return json.load(config_file)

    def _create_variables(self):
        config = self.config
        dva = config.get("dva_booking", {})
        schedule = config.get("schedule", {})
        whatsapp = config.get("whatsapp", {})
        email = config.get("email", {})
        sms = config.get("sms", {})
        notifications = config.get("notifications", {})

        self.booking_vars = {
            "licence_number": tk.StringVar(value=dva.get("licence_number", "")),
            "theory_cert_number": tk.StringVar(value=dva.get("theory_cert_number", "")),
            "date_of_birth": tk.StringVar(value=dva.get("date_of_birth", "")),
            "test_category": tk.StringVar(value=dva.get("test_category", "B")),
        }
        self.interval_var = tk.StringVar(value=str(schedule.get("check_interval_minutes", 5)))
        self.start_hour_var = tk.StringVar(value=str(schedule.get("start_hour", 7)))
        self.end_hour_var = tk.StringVar(value=str(schedule.get("end_hour", 17)))
        self.day_vars = {
            day: tk.BooleanVar(value=day in schedule.get("days", list(DAYS[:6])))
            for day in DAYS
        }
        self.whatsapp_enabled = tk.BooleanVar(value=whatsapp.get("enabled", False))
        self.whatsapp_vars = {
            "account_sid": tk.StringVar(value=whatsapp.get("account_sid", "")),
            "auth_token": tk.StringVar(value=whatsapp.get("auth_token", "")),
            "from_number": tk.StringVar(
                value=whatsapp.get("from_number", "whatsapp:+14155238886")
            ),
            "to_number": tk.StringVar(value=whatsapp.get("to_number", "")),
        }
        self.email_enabled = tk.BooleanVar(value=email.get("enabled", False))
        self.email_vars = {
            "smtp_server": tk.StringVar(value=email.get("smtp_server", "smtp.gmail.com")),
            "smtp_port": tk.StringVar(value=str(email.get("smtp_port", 587))),
            "sender_email": tk.StringVar(value=email.get("sender_email", "")),
            "recipient_email": tk.StringVar(value=email.get("recipient_email", "")),
            "sender_password": tk.StringVar(value=email.get("sender_password", "")),
        }
        self.sms_enabled = tk.BooleanVar(value=sms.get("enabled", False))
        self.sms_vars = {
            "account_sid": tk.StringVar(value=sms.get("account_sid", "")),
            "auth_token": tk.StringVar(value=sms.get("auth_token", "")),
            "from_number": tk.StringVar(value=sms.get("from_number", "")),
            "to_number": tk.StringVar(value=sms.get("to_number", "")),
        }
        self.desktop_alert = tk.BooleanVar(value=notifications.get("desktop_alert", False))

    def _build_ui(self):
        header = ttk.Frame(self.root, padding=(12, 10))
        header.pack(fill="x")
        ttk.Label(header, text="Larne Test Checker", font=("", 18, "bold")).pack(side="left")
        ttk.Checkbutton(
            header,
            text="Show credentials",
            variable=self.show_secrets,
            command=self._toggle_secrets,
        ).pack(side="right")

        ttk.Label(
            self.root,
            text=f"Settings are stored locally in {CONFIG_PATH.name} (excluded from Git).",
            padding=(12, 0, 12, 8),
        ).pack(anchor="w")

        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=12)
        booking_tab = ttk.Frame(notebook, padding=16)
        schedule_tab = ttk.Frame(notebook, padding=16)
        alerts_tab = ttk.Frame(notebook, padding=16)
        notebook.add(booking_tab, text="Booking")
        notebook.add(schedule_tab, text="Schedule")
        notebook.add(alerts_tab, text="Alerts")

        self._build_booking_tab(booking_tab)
        self._build_schedule_tab(schedule_tab)
        self._build_alerts_tab(alerts_tab)

        controls = ttk.Frame(self.root, padding=(12, 10))
        controls.pack(fill="x")
        self.save_button = ttk.Button(controls, text="Save settings", command=self.save_settings)
        self.save_button.pack(side="left")
        self.check_button = ttk.Button(controls, text="Check now", command=self.check_now)
        self.check_button.pack(side="left", padx=(8, 0))
        self.start_button = ttk.Button(controls, text="Start monitoring", command=self.start_monitoring)
        self.start_button.pack(side="left", padx=(8, 0))
        self.stop_button = ttk.Button(
            controls, text="Stop monitoring", command=self.stop_monitoring, state="disabled"
        )
        self.stop_button.pack(side="left", padx=(8, 0))
        self.status_var = tk.StringVar(value="Ready. Save your settings before the first check.")
        ttk.Label(self.root, textvariable=self.status_var, padding=(12, 0, 12, 8)).pack(anchor="w")

        log_frame = ttk.LabelFrame(self.root, text="Activity log", padding=8)
        log_frame.pack(fill="both", padx=12, pady=(0, 12), expand=False)
        self.log_text = tk.Text(log_frame, height=8, wrap="word", state="disabled")
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def _build_booking_tab(self, parent):
        parent.columnconfigure(1, weight=1)
        row = 0
        ttk.Label(parent, text="Test centre").grid(row=row, column=0, sticky="w", pady=5)
        ttk.Label(parent, text="Larne (fixed)").grid(row=row, column=1, sticky="w", pady=5)
        row += 1
        for key, label, secret in (
            ("licence_number", "Driving licence number", False),
            ("theory_cert_number", "Theory certificate number", False),
            ("date_of_birth", "Date of birth (DD/MM/YYYY)", False),
            ("test_category", "Test category", False),
        ):
            self._add_field(parent, row, label, self.booking_vars[key], secret=secret)
            row += 1
        ttk.Label(
            parent,
            text="The checker is limited to Larne and currently searches for availability; it does not book tests.",
            wraplength=680,
        ).grid(row=row, column=0, columnspan=2, sticky="w", pady=(16, 0))

    def _build_schedule_tab(self, parent):
        parent.columnconfigure(1, weight=1)
        self._add_field(parent, 0, "Minutes between checks (minimum 5)", self.interval_var)
        self._add_field(parent, 1, "Start hour (local time, 0-23)", self.start_hour_var)
        self._add_field(parent, 2, "End hour (local time, 1-24)", self.end_hour_var)
        ttk.Label(parent, text="Days").grid(row=3, column=0, sticky="nw", pady=8)
        days_frame = ttk.Frame(parent)
        days_frame.grid(row=3, column=1, sticky="w", pady=8)
        for index, day in enumerate(DAYS):
            ttk.Checkbutton(
                days_frame,
                text=day.capitalize(),
                variable=self.day_vars[day],
            ).grid(row=index // 4, column=index % 4, sticky="w", padx=(0, 12), pady=3)
        ttk.Label(
            parent,
            text="The five-minute minimum helps avoid excessive requests to the DVA service.",
            wraplength=680,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(16, 0))

    def _build_alerts_tab(self, parent):
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        canvas = tk.Canvas(parent, highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        content = ttk.Frame(canvas)
        content_window = canvas.create_window((0, 0), window=content, anchor="nw")
        content.bind(
            "<Configure>",
            lambda _event: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(content_window, width=event.width),
        )
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        parent = content
        parent.columnconfigure(0, weight=1)
        whatsapp = ttk.LabelFrame(parent, text="WhatsApp via Twilio", padding=10)
        whatsapp.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        whatsapp.columnconfigure(1, weight=1)
        ttk.Checkbutton(whatsapp, text="Enable WhatsApp alerts", variable=self.whatsapp_enabled).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )
        self._add_field(whatsapp, 1, "Twilio Account SID", self.whatsapp_vars["account_sid"], secret=True)
        self._add_field(whatsapp, 2, "Twilio Auth Token", self.whatsapp_vars["auth_token"], secret=True)
        self._add_field(whatsapp, 3, "Twilio WhatsApp sender", self.whatsapp_vars["from_number"])
        self._add_field(whatsapp, 4, "Recipient (include country code)", self.whatsapp_vars["to_number"])

        email = ttk.LabelFrame(parent, text="Email via SMTP", padding=10)
        email.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        email.columnconfigure(1, weight=1)
        ttk.Checkbutton(email, text="Enable email alerts", variable=self.email_enabled).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )
        for row, key, label, secret in (
            (1, "smtp_server", "SMTP server", False),
            (2, "smtp_port", "SMTP port", False),
            (3, "sender_email", "Sender email", False),
            (4, "recipient_email", "Recipient email", False),
            (5, "sender_password", "SMTP password / app password", True),
        ):
            self._add_field(email, row, label, self.email_vars[key], secret=secret)

        sms = ttk.LabelFrame(parent, text="SMS via Twilio (optional)", padding=10)
        sms.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        sms.columnconfigure(1, weight=1)
        ttk.Checkbutton(sms, text="Enable SMS alerts", variable=self.sms_enabled).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )
        for row, key, label, secret in (
            (1, "account_sid", "Twilio Account SID", True),
            (2, "auth_token", "Twilio Auth Token", True),
            (3, "from_number", "Twilio sender number", False),
            (4, "to_number", "Recipient number", False),
        ):
            self._add_field(sms, row, label, self.sms_vars[key], secret=secret)

        ttk.Checkbutton(
            parent,
            text="macOS desktop notifications",
            variable=self.desktop_alert,
        ).grid(row=3, column=0, sticky="w")
        ttk.Label(
            parent,
            text="Email is sent for found slots. The recurring no-slots status message is WhatsApp-only.",
            wraplength=680,
        ).grid(row=4, column=0, sticky="w", pady=(8, 0))

    def _add_field(self, parent, row, label, variable, secret=False):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 14), pady=5)
        entry = ttk.Entry(
            parent,
            textvariable=variable,
            show="*" if secret and not self.show_secrets.get() else "",
            width=48,
        )
        entry.grid(row=row, column=1, sticky="ew", pady=5)
        if secret:
            self.secret_entries.append(entry)

    def _toggle_secrets(self):
        show = "" if self.show_secrets.get() else "*"
        for entry in self.secret_entries:
            entry.configure(show=show)

    def _collect_config(self):
        config = json.loads(json.dumps(self.config))
        config["dva_booking"].update({
            key: variable.get().strip()
            for key, variable in self.booking_vars.items()
        })
        config["dva_booking"]["preferred_centres"] = ["LARNE"]
        config["schedule"] = {
            "check_interval_minutes": int(self.interval_var.get()),
            "days": [day for day in DAYS if self.day_vars[day].get()],
            "start_hour": int(self.start_hour_var.get()),
            "end_hour": int(self.end_hour_var.get()),
        }
        config["whatsapp"] = {
            **config.get("whatsapp", {}),
            "enabled": self.whatsapp_enabled.get(),
            "provider": "twilio",
            **{key: variable.get().strip() for key, variable in self.whatsapp_vars.items()},
        }
        config["email"] = {
            **config.get("email", {}),
            "enabled": self.email_enabled.get(),
            **{key: variable.get().strip() for key, variable in self.email_vars.items()},
            "smtp_port": int(self.email_vars["smtp_port"].get()),
        }
        config["sms"] = {
            **config.get("sms", {}),
            "enabled": self.sms_enabled.get(),
            **{key: variable.get().strip() for key, variable in self.sms_vars.items()},
        }
        config.setdefault("notifications", {})["desktop_alert"] = self.desktop_alert.get()
        validate_config(config)
        return config

    def save_settings(self):
        try:
            config = self._collect_config()
            save_config_file(config)
        except (OSError, TypeError, ValueError) as error:
            messagebox.showerror("Could not save settings", str(error), parent=self.root)
            return False
        self.config = config
        self.status_var.set(f"Settings saved to {CONFIG_PATH.name}.")
        return True

    def check_now(self):
        if self.monitoring or self.check_running:
            return
        if not self.save_settings():
            return
        self.check_running = True
        self.check_button.configure(state="disabled")
        self.start_button.configure(state="disabled")
        self.status_var.set("Checking Larne for available slots…")
        threading.Thread(target=self._check_once, daemon=True).start()

    def _check_once(self):
        try:
            from checker import DVASlotChecker, load_config

            found = DVASlotChecker(load_config()).run_check()
            self.events.put(("status", "Possible slot found." if found else "No slots found."))
        except Exception as error:
            logger.exception("Single check failed")
            self.events.put(("status", f"Check failed: {error}"))
        finally:
            self.events.put(("check_finished", None))

    def start_monitoring(self):
        if self.monitoring or self.check_running:
            return
        if not self.save_settings():
            return
        self.monitoring = True
        self.stop_event.clear()
        self.start_button.configure(state="disabled")
        self.check_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.status_var.set("Monitoring started.")
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()

    def _monitor_loop(self):
        while not self.stop_event.is_set():
            try:
                from checker import DVASlotChecker, is_within_schedule, load_config

                config = load_config()
                schedule = config["schedule"]
                if is_within_schedule(config):
                    self.events.put(("status", "Checking Larne…"))
                    found = DVASlotChecker(config).run_check()
                    self.events.put(
                        ("status", "Possible slot found." if found else "No slots found.")
                    )
                    wait_seconds = int(schedule["check_interval_minutes"]) * 60
                else:
                    self.events.put(("status", "Outside configured schedule; waiting."))
                    wait_seconds = 300
            except Exception as error:
                logger.exception("Monitoring check failed")
                self.events.put(("status", f"Monitoring error: {error}"))
                wait_seconds = 60
            self.stop_event.wait(wait_seconds)
        self.events.put(("monitor_stopped", None))

    def stop_monitoring(self):
        self.stop_event.set()
        self.status_var.set("Stopping after the current check…")
        self.stop_button.configure(state="disabled")

    def _process_events(self):
        try:
            while True:
                event, value = self.events.get_nowait()
                if event == "log":
                    self.log_text.configure(state="normal")
                    self.log_text.insert("end", value + "\n")
                    line_count = int(self.log_text.index("end-1c").split(".")[0])
                    if line_count > 500:
                        self.log_text.delete("1.0", f"{line_count - 500}.0")
                    self.log_text.see("end")
                    self.log_text.configure(state="disabled")
                elif event == "status":
                    self.status_var.set(value)
                elif event == "check_finished":
                    self.check_running = False
                    if not self.monitoring:
                        self.check_button.configure(state="normal")
                        self.start_button.configure(state="normal")
                elif event == "monitor_stopped":
                    self.monitoring = False
                    self.stop_button.configure(state="disabled")
                    self.check_button.configure(state="normal")
                    self.start_button.configure(state="normal")
                    self.status_var.set("Monitoring stopped.")
        except queue.Empty:
            pass
        self.root.after(150, self._process_events)

    def close(self):
        self.stop_event.set()
        logger.removeHandler(self.log_handler)
        self.root.destroy()


def main():
    root = tk.Tk()
    CheckerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
