"""
Desktop window for the IP Address Info App (Project Activity 4, feature 4).

Run with:  python gui.py
Uses tkinter, which is included with Python on Windows and macOS.

The window only handles buttons and labels. All the real work is done by
ip_info.lookup(), ip_info.export_json() and ip_info.export_csv(), which are
covered by the automated tests. The lookup runs in a background thread so
the window does not freeze while the app waits for the APIs or retries.
"""
import queue
import threading
import tkinter as tk
from tkinter import filedialog, ttk

import ip_info

ROWS = [
    ("IPv4 Address", "ipv4"),
    ("IPv6 Address", "ipv6"),
    ("ISP / Org", "isp"),
    ("ASN", "asn"),
    ("Country", "country"),
    ("Country code", "country_code"),
    ("City", "city"),
    ("Region", "region"),
    ("Timezone", "timezone"),
]


class App:
    """The main window."""

    def __init__(self, root):
        self.root = root
        self.report = None
        self.results = queue.Queue()

        root.title("IP Address Info")
        root.geometry("500x470")
        root.resizable(False, False)

        frame = ttk.Frame(root, padding=16)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="IP Address Info",
                  font=("Segoe UI", 16, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(frame, text="Type an IPv4 or IPv6 address, or leave the "
                  "box empty to check your own public IP.",
                  wraplength=460).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(0, 10))

        self.entry = ttk.Entry(frame, width=36)
        self.entry.grid(row=2, column=0, columnspan=2, sticky="we")
        self.entry.bind("<Return>", lambda event: self.start_lookup())
        self.lookup_button = ttk.Button(frame, text="Look up",
                                        command=self.start_lookup)
        self.lookup_button.grid(row=2, column=2, padx=(8, 0))

        ttk.Separator(frame).grid(row=3, column=0, columnspan=3,
                                  sticky="we", pady=10)

        self.values = {}
        for index, (label, key) in enumerate(ROWS, start=4):
            ttk.Label(frame, text=label + ":").grid(
                row=index, column=0, sticky="w", pady=2)
            var = tk.StringVar(value="-")
            ttk.Label(frame, textvariable=var).grid(
                row=index, column=1, columnspan=2, sticky="w", pady=2)
            self.values[key] = var

        last = 4 + len(ROWS)
        ttk.Separator(frame).grid(row=last, column=0, columnspan=3,
                                  sticky="we", pady=10)
        self.json_button = ttk.Button(
            frame, text="Save JSON", state="disabled",
            command=lambda: self.save("json"))
        self.json_button.grid(row=last + 1, column=0, sticky="w")
        self.csv_button = ttk.Button(
            frame, text="Save CSV", state="disabled",
            command=lambda: self.save("csv"))
        self.csv_button.grid(row=last + 1, column=1, sticky="w")

        self.status = tk.StringVar(value="Ready.")
        ttk.Label(frame, textvariable=self.status, wraplength=460).grid(
            row=last + 2, column=0, columnspan=3, sticky="w", pady=(10, 0))

    def start_lookup(self):
        """Start a lookup in a background thread."""
        text = self.entry.get()
        self.lookup_button.config(state="disabled")
        self.status.set("Looking up, please wait...")
        threading.Thread(
            target=lambda: self.results.put(ip_info.lookup(text)),
            daemon=True).start()
        self.root.after(100, self.check_results)

    def check_results(self):
        """Show the result when the background thread has finished."""
        try:
            report, error = self.results.get_nowait()
        except queue.Empty:
            self.root.after(100, self.check_results)
            return

        self.lookup_button.config(state="normal")
        if error:
            self.status.set("Error: " + error)
            return

        self.report = report
        for key, var in self.values.items():
            var.set(report[key])
        self.json_button.config(state="normal")
        self.csv_button.config(state="normal")
        self.status.set("Done.")

    def save(self, kind):
        """Ask where to save, then export the current result."""
        if self.report is None:
            return
        path = filedialog.asksaveasfilename(
            defaultextension="." + kind,
            initialfile="ip_report." + kind,
            filetypes=[(kind.upper() + " file", "*." + kind)])
        if not path:
            return
        if kind == "json":
            ip_info.export_json(self.report, path)
        else:
            ip_info.export_csv(self.report, path)
        self.status.set("Saved " + path)


def main():
    """Open the window."""
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
