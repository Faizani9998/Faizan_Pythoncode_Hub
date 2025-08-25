# thermometer.py
# Visual Thermometer (Tkinter) with optional DS18B20 support (Raspberry Pi)
# If no sensor is found, runs in a smooth simulation mode.

import tkinter as tk
from tkinter import ttk
import random, time, os, glob, sys

###############################################################################
# Sensor helpers (DS18B20 on Raspberry Pi)
###############################################################################

def _find_ds18b20_file():
    """Return path to the first DS18B20 w1_slave file, or None if not found."""
    base = "/sys/bus/w1/devices/"
    try:
        devices = glob.glob(os.path.join(base, "28-*"))
        if not devices:
            return None
        return os.path.join(devices[0], "w1_slave")
    except Exception:
        return None

def _read_ds18b20_celsius(w1_slave_file):
    """Read DS18B20 temperature °C from its w1_slave file. Raise on failure."""
    with open(w1_slave_file, "r") as f:
        lines = f.read().strip().splitlines()
    if len(lines) < 2 or "YES" not in lines[0]:
        raise RuntimeError("Sensor CRC not ready")
    # second line contains 't=xxxxx'
    parts = lines[1].split("t=")
    if len(parts) != 2:
        raise RuntimeError("Temperature parse error")
    milli_c = int(parts[1])
    return milli_c / 1000.0

###############################################################################
# Main App
###############################################################################

class ThermometerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Visual Thermometer (Python)")
        self.geometry("420x520")
        self.minsize(420, 520)

        # State
        self.running = True
        self.unit = tk.StringVar(value="C")   # "C" or "F"
        self.temp_c_target = 36.7
        self.temp_c = 36.5
        self.alpha = 0.18                     # smoothing factor for EMA
        self.min_c = 30.0
        self.max_c = 45.0
        self.fever_threshold_c = 38.0
        self.tick_step_c = 1.0

        # Try to find DS18B20
        self.sensor_file = _find_ds18b20_file()

        # UI
        self._build_ui()

        # Kick off loop
        self.after(200, self._update_loop)

    # ---------------- UI ----------------
    def _build_ui(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        # Left: Canvas; Right: controls
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        main = ttk.Frame(root)
        main.pack(fill="both", expand=True)

        left = ttk.Frame(main)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        right = ttk.Frame(main)
        right.grid(row=0, column=1, sticky="n", padx=(12, 0))

        main.columnconfigure(0, weight=1)
        main.rowconfigure(0, weight=1)

        # Canvas for thermometer
        self.canvas_w = 220
        self.canvas_h = 460
        self.canvas = tk.Canvas(left, width=self.canvas_w, height=self.canvas_h, bg="#111111", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Geometry for thermometer
        self.tube_x1 = 90
        self.tube_x2 = 130
        self.tube_top = 30
        self.bulb_radius = 34
        self.bulb_center_y = self.canvas_h - 40
        self.bulb_center_x = (self.tube_x1 + self.tube_x2) // 2
        self.tube_bottom = self.bulb_center_y - self.bulb_radius + 2

        # Draw static parts
        self._draw_static()

        # Dynamic items (mercury + readout)
        self.mercury = self.canvas.create_rectangle(
            self.tube_x1+3, self.tube_bottom, self.tube_x2-3, self.tube_bottom,  # will update Y later
            fill="#e83939", outline=""
        )
        self.mercury_bulb = self.canvas.create_oval(
            self.bulb_center_x - self.bulb_radius + 5, self.bulb_center_y - self.bulb_radius + 5,
            self.bulb_center_x + self.bulb_radius - 5, self.bulb_center_y + self.bulb_radius - 5,
            fill="#e83939", outline=""
        )
        self.readout = self.canvas.create_text(
            self.canvas_w - 10, 20, text="--.- °C  |  --.- °F",
            anchor="ne", fill="#EEEEEE", font=("Segoe UI", 14, "bold")
        )
        self.status_text = self.canvas.create_text(
            self.canvas_w - 10, 44, text=("Sensor: DS18B20" if self.sensor_file else "Sensor: Simulated"),
            anchor="ne", fill="#AAAAAA", font=("Segoe UI", 10)
        )

        # Controls
        lbl = ttk.Label(right, text="Controls", font=("Segoe UI", 12, "bold"))
        lbl.grid(row=0, column=0, sticky="w", pady=(0, 8))

        # Start/Stop
        self.btn_toggle = ttk.Button(right, text="⏸︎ Pause", command=self._toggle_run)
        self.btn_toggle.grid(row=1, column=0, sticky="ew", pady=4)

        # Unit toggle
        unit_frame = ttk.LabelFrame(right, text="Units")
        unit_frame.grid(row=2, column=0, sticky="ew", pady=8)
        ttk.Radiobutton(unit_frame, text="°C", value="C", variable=self.unit, command=self._redraw_ticks).grid(row=0, column=0, padx=6, pady=4, sticky="w")
        ttk.Radiobutton(unit_frame, text="°F", value="F", variable=self.unit, command=self._redraw_ticks).grid(row=0, column=1, padx=6, pady=4, sticky="w")

        # Range
        rng = ttk.LabelFrame(right, text="Range (°C)")
        rng.grid(row=3, column=0, sticky="ew", pady=8)
        self.min_var = tk.DoubleVar(value=self.min_c)
        self.max_var = tk.DoubleVar(value=self.max_c)
        rowi = 0
        ttk.Label(rng, text="Min").grid(row=rowi, column=0, sticky="w")
        ttk.Entry(rng, textvariable=self.min_var, width=6).grid(row=rowi, column=1, sticky="w", padx=6)
        rowi += 1
        ttk.Label(rng, text="Max").grid(row=rowi, column=0, sticky="w")
        ttk.Entry(rng, textvariable=self.max_var, width=6).grid(row=rowi, column=1, sticky="w", padx=6)
        rowi += 1
        ttk.Button(rng, text="Apply", command=self._apply_range).grid(row=rowi, column=0, columnspan=2, pady=6, sticky="ew")

        # Fever threshold
        fever = ttk.LabelFrame(right, text="Fever Threshold")
        fever.grid(row=4, column=0, sticky="ew", pady=8)
        self.fever_var = tk.DoubleVar(value=self.fever_threshold_c)
        ttk.Entry(fever, textvariable=self.fever_var, width=6).grid(row=0, column=0, sticky="w", padx=6, pady=4)
        ttk.Label(fever, text="°C").grid(row=0, column=1, sticky="w")

        # Quit
        ttk.Button(right, text="Quit", command=self.destroy).grid(row=99, column=0, sticky="ew", pady=(12,0))

        for c in range(1):
            right.columnconfigure(c, weight=1)

        # ttk theme (optional nicer look)
        try:
            self.style = ttk.Style(self)
            if "clam" in self.style.theme_names():
                self.style.theme_use("clam")
        except Exception:
            pass

    def _draw_static(self):
        # Glass tube
        self.canvas.create_rectangle(
            self.tube_x1, self.tube_top, self.tube_x2, self.tube_bottom,
            outline="#D0D0D0", width=3
        )
        # Bulb outline
        self.canvas.create_oval(
            self.bulb_center_x - self.bulb_radius, self.bulb_center_y - self.bulb_radius,
            self.bulb_center_x + self.bulb_radius, self.bulb_center_y + self.bulb_radius,
            outline="#D0D0D0", width=3
        )
        # Title
        self.canvas.create_text(
            10, 20, anchor="nw", text="Thermometer", fill="#DDDDDD",
            font=("Segoe UI", 14, "bold")
        )

        # Ticks + labels
        self._draw_ticks()

    def _redraw_ticks(self):
        # Clear and re-draw ticks on unit change
        self._clear_ticks()
        self._draw_ticks()

    def _clear_ticks(self):
        # Remove existing tick lines/labels (rudimentary: delete all line/text in tick area)
        # Simpler approach: recreate entire canvas background behind ticks
        # Here, we search by tag to keep it clean.
        self.canvas.delete("ticks")

    def _draw_ticks(self):
        # draw ticks from min_c to max_c each 1°C
        tick_len_major = 16
        tick_len_minor = 9
        text_x = self.tube_x2 + 10
        c = self.min_c
        while c <= self.max_c + 1e-6:
            y = self._value_to_y(c)
            is_major = abs((c - int(c))) < 1e-6
            length = tick_len_major if is_major else tick_len_minor
            self.canvas.create_line(self.tube_x2 + 2, y, self.tube_x2 + 2 + length, y, fill="#BBBBBB", tags="ticks")
            if is_major:
                label = f"{int(c)}°C" if self.unit.get() == "C" else f"{int(round(c*9/5+32))}°F"
                self.canvas.create_text(text_x + tick_len_major, y, anchor="w", text=label, fill="#BBBBBB", font=("Segoe UI", 9), tags="ticks")
            c += 1.0

    # ------------- Logic -------------
    def _apply_range(self):
        try:
            mn = float(self.min_var.get())
            mx = float(self.max_var.get())
            if mx <= mn + 0.1:
                return
            self.min_c, self.max_c = mn, mx
            self._redraw_ticks()
        except Exception:
            pass

    def _value_to_y(self, temp_c):
        # clamp
        t = min(max(temp_c, self.min_c), self.max_c)
        # map [min_c, max_c] -> [tube_bottom-2, tube_top+2] (inverted y downwards)
        span_px = (self.tube_bottom - 2) - (self.tube_top + 2)
        frac = (t - self.min_c) / (self.max_c - self.min_c)
        y = (self.tube_bottom - 2) - frac * span_px
        return y

    def _toggle_run(self):
        self.running = not self.running
        self.btn_toggle.config(text="▶︎ Resume" if not self.running else "⏸︎ Pause")

    def _update_loop(self):
        # Read target temperature
        self._read_target_temp()

        # Smooth toward target
        self.temp_c += self.alpha * (self.temp_c_target - self.temp_c)

        # Update visuals
        self._render_thermometer(self.temp_c)

        # Schedule next
        self.after(300, self._update_loop)

    def _read_target_temp(self):
        if not self.running:
            return
        # Prefer DS18B20 if available
        if self.sensor_file:
            try:
                t = _read_ds18b20_celsius(self.sensor_file)
                # sanity clamp human ranges if desired; here we accept raw
                self.temp_c_target = t
                return
            except Exception:
                # sensor transient: fall back to last target (no change)
                pass

        # Simulated drift around 36.6 °C
        jitter = random.uniform(-0.06, 0.06)
        drift_toward = 36.6 + random.uniform(-0.15, 0.15)
        self.temp_c_target += 0.08 * (drift_toward - self.temp_c_target) + jitter
        # clamp to visual range a bit wider than tube, then will be clamped visually
        self.temp_c_target = max(self.min_c - 2, min(self.max_c + 2, self.temp_c_target))

    def _render_thermometer(self, temp_c):
        y = self._value_to_y(temp_c)

        # Mercury column height
        self.canvas.coords(self.mercury, self.tube_x1+3, y, self.tube_x2-3, self.tube_bottom)

        # Fever hint: change mercury color and bell
        is_fever = temp_c >= self.fever_var.get()
        fill = "#e83939" if not is_fever else "#ff5a5a"
        self.canvas.itemconfig(self.mercury, fill=fill)
        self.canvas.itemconfig(self.mercury_bulb, fill=fill)

        # Readout text
        c = temp_c
        f = (c * 9/5) + 32
        self.canvas.itemconfig(self.readout, text=f"{c:0.1f} °C  |  {f:0.1f} °F")

        # Fever ping
        if is_fever and self.running:
            try:
                self.bell()
            except Exception:
                pass

    # ------------- Close -------------
    def destroy(self):
        self.running = False
        super().destroy()

if __name__ == "__main__":
    app = ThermometerApp()
    app.mainloop()
