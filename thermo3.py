# human_temp_meter_zoom.py
# Human Multi‑Point Temperature Meter (Animated) — spacious canvas + LIVE ZOOM

import tkinter as tk
from tkinter import ttk
import random, time, math

# ───────── Canvas & margins (tweak for more/less space) ─────────
CANVAS_W, CANVAS_H = 720, 760
MARGIN_L, MARGIN_R, MARGIN_T, MARGIN_B = 70, 70, 80, 90

BG = "#0f1117"

# Base body anchor (torso center) before zoom; kept constant while zooming
BODY_CX = (MARGIN_L + (CANVAS_W - MARGIN_R)) // 2
BODY_CY = MARGIN_T + 160

# Base body proportions (these are scaled by zoom)
TORSO_W_BASE, TORSO_H_BASE = 120, 210
HEAD_R_BASE = 28
ARM_REACH_BASE = 110
LEG_DROP_BASE = 120

# Colors
COLOR_COOL   = "#1fa3ff"
COLOR_NORMAL = "#2ecc71"
COLOR_WARM   = "#f6c343"
COLOR_FEVER  = "#ff5a5a"

def c_to_f(c): return c * 9/5 + 32
def lerp(a, b, t): return a + (b - a) * t
def clamp(x, a, b): return max(a, min(b, x))

# ───────── Sites defined as offsets from BODY_CX/BODY_CY (pre‑zoom) ─────────
# name, (dx,dy), normal_min_C, normal_max_C, fever_C
SITES_DEFAULT = [
    ("Forehead",      (  0, -110), 36.0, 37.2, 38.0),
    ("Ear (Tymp.)",   ( +40, -115), 36.1, 37.8, 38.3),
    ("Oral",          (  0,  -55), 36.1, 37.2, 38.0),
    ("Axilla",        ( -55,  -15), 35.5, 37.0, 37.8),
    ("Rectal",        (  0,  +80), 36.6, 37.9, 38.5),
    ("Skin",          ( +55,  +20), 33.0, 36.0, 37.5),
]  # comment two out if you want exactly 4

class HumanTempApp(tk.Tk):
    def __init__(self, sites=SITES_DEFAULT):
        super().__init__()
        self.title("Human Multi‑Point Temperature Meter (Zoomable)")
        panel_w = 300
        self.geometry(f"{CANVAS_W + panel_w}x{CANVAS_H + 20}")
        self.minsize(CANVAS_W + panel_w, CANVAS_H + 20)

        # State
        self.running = True
        self.unit = tk.StringVar(value="C")
        self.alpha = 0.15
        self.tick_ms = 300
        self.scale = 1.00  # live zoom (0.6–1.6)

        # UI
        self._build_ui(panel_w)

        # Sites (store base offsets so zoom can recompute absolute XY)
        self.sites = []
        for name, (dx, dy), nmin, nmax, fever in sites:
            self._add_site(name, dx, dy, nmin, nmax, fever)

        # Silhouette item IDs (for redraw on zoom)
        self.silhouette_ids = []
        self._redraw_silhouette()

        # First layout pass
        self._relayout_sites()

        # Start updates
        self.after(self.tick_ms, self._update_loop)

    # ───────── UI ─────────
    def _build_ui(self, panel_w):
        root = ttk.Frame(self, padding=10)
        root.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(root, width=CANVAS_W, height=CANVAS_H, bg=BG, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        panel = ttk.Frame(root, width=panel_w)
        panel.grid(row=0, column=1, sticky="n")
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)

        ttk.Label(panel, text="Controls", font=("Segoe UI", 13, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.btn_toggle = ttk.Button(panel, text="⏸︎ Pause", command=self._toggle_run)
        self.btn_toggle.grid(row=1, column=0, sticky="ew", pady=4)

        # Units
        unit_box = ttk.LabelFrame(panel, text="Units")
        unit_box.grid(row=2, column=0, sticky="ew", pady=8)
        ttk.Radiobutton(unit_box, text="°C", value="C", variable=self.unit).grid(row=0, column=0, padx=6, pady=4, sticky="w")
        ttk.Radiobutton(unit_box, text="°F", value="F", variable=self.unit).grid(row=0, column=1, padx=6, pady=4, sticky="w")

        self.chk_pulse = tk.BooleanVar(value=True)
        ttk.Checkbutton(panel, text="Pulse on fever", variable=self.chk_pulse).grid(row=3, column=0, sticky="w", pady=4)

        # Zoom slider
        zoom_box = ttk.LabelFrame(panel, text="Zoom")
        zoom_box.grid(row=4, column=0, sticky="ew", pady=8)
        self.zoom_val = tk.DoubleVar(value=self.scale)
        self.zoom_label = ttk.Label(zoom_box, text="100 %")
        self.zoom_label.grid(row=0, column=0, sticky="w", padx=4)
        slider = ttk.Scale(zoom_box, from_=0.6, to=1.6, variable=self.zoom_val, command=self._on_zoom)
        slider.grid(row=0, column=1, sticky="ew", padx=6, pady=6)
        zoom_box.columnconfigure(1, weight=1)

        ttk.Separator(panel).grid(row=5, column=0, sticky="ew", pady=10)
        ttk.Label(panel, text="Tip:", font=("Segoe UI", 11, "bold")).grid(row=6, column=0, sticky="w")
        ttk.Label(panel, text="Use Zoom to give more canvas space or\nmake the body bigger/smaller.", justify="left").grid(row=7, column=0, sticky="w", pady=(2, 8))
        ttk.Button(panel, text="Quit", command=self.destroy).grid(row=8, column=0, sticky="ew", pady=(10, 0))

        # Canvas header / readout / timestamp
        self.canvas.create_text(
            MARGIN_L, MARGIN_T - 36, anchor="nw", fill="#e0e0e0",
            text="Human Temperature Meter", font=("Segoe UI", 18, "bold")
        )
        self.readout_text = self.canvas.create_text(
            CANVAS_W - MARGIN_R, MARGIN_T - 32, anchor="ne",
            fill="#eeeeee", text="—", font=("Segoe UI", 14, "bold")
        )
        self.timestamp = self.canvas.create_text(
            CANVAS_W // 2, CANVAS_H - MARGIN_B + 28,
            anchor="s", fill="#bbbbbb", font=("Segoe UI", 11, "italic"), text=""
        )

    # ───────── Silhouette drawing (scaled) ─────────
    def _redraw_silhouette(self):
        # Clear previous
        for i in self.silhouette_ids:
            self.canvas.delete(i)
        self.silhouette_ids.clear()

        s = self.scale
        cx, cy = BODY_CX, BODY_CY
        torso_w = TORSO_W_BASE * s
        torso_h = TORSO_H_BASE * s
        head_r  = HEAD_R_BASE  * s
        arm_r   = ARM_REACH_BASE * s
        leg_d   = LEG_DROP_BASE  * s

        torso_top = cy - torso_h/2
        torso_bot = cy + torso_h/2

        # Torso (rounded)
        self.silhouette_ids.append(
            self.canvas.create_oval(cx - torso_w/2, torso_top - 30*s, cx + torso_w/2, torso_top + 30*s,
                                    outline="#e0e0e0", width=2)
        )
        self.silhouette_ids.append(
            self.canvas.create_rectangle(cx - (torso_w/2 - 6*s), torso_top + 10*s,
                                         cx + (torso_w/2 - 6*s), torso_bot - 10*s,
                                         outline="#e0e0e0", width=2)
        )
        # Head
        self.silhouette_ids.append(
            self.canvas.create_oval(cx - head_r, torso_top - 2*head_r - 6*s,
                                    cx + head_r, torso_top - 6*s,
                                    outline="#e0e0e0", width=2)
        )
        # Arms
        self.silhouette_ids.append(
            self.canvas.create_line(cx - torso_w/2, cy - 10*s, cx - arm_r, cy + 45*s,
                                    fill="#e0e0e0", width=2)
        )
        self.silhouette_ids.append(
            self.canvas.create_line(cx + torso_w/2, cy - 10*s, cx + arm_r, cy + 45*s,
                                    fill="#e0e0e0", width=2)
        )
        # Legs
        self.silhouette_ids.append(
            self.canvas.create_line(cx - 18*s, torso_bot, cx - 36*s, torso_bot + leg_d,
                                    fill="#e0e0e0", width=2)
        )
        self.silhouette_ids.append(
            self.canvas.create_line(cx + 18*s, torso_bot, cx + 36*s, torso_bot + leg_d,
                                    fill="#e0e0e0", width=2)
        )

    # ───────── Sites ─────────
    def _add_site(self, name, dx, dy, nmin, nmax, fever):
        # Store base offsets so zoom can recompute absolute positions
        site = {
            "name": name, "dx": dx, "dy": dy,
            "nmin": nmin, "nmax": nmax, "fever": fever,
            "value": lerp(nmin, nmax, 0.55), "target": lerp(nmin, nmax, 0.55),
            "pulse": 0.0,
            # graphics ids (created now)
            "ring": None, "disc": None, "label": None, "value_text": None, "hint": None,
            # runtime absolute position
            "x": BODY_CX + dx, "y": BODY_CY + dy,
            # base radii (scaled later)
            "r_outer_base": 24, "r_inner_base": 18
        }

        # Create graphical elements (positions will be set in _relayout_sites)
        site["ring"] = self.canvas.create_oval(0, 0, 0, 0, outline="#3a3a42", width=4)
        site["disc"] = self.canvas.create_oval(0, 0, 0, 0, outline="", fill=COLOR_NORMAL)

        site["label"] = self.canvas.create_text(0, 0, anchor="n",
                        fill="#dddddd", text=name, font=("Segoe UI", 11, "bold"))
        site["value_text"] = self.canvas.create_text(0, 0, anchor="n",
                        fill="#cfcfcf", text="--.- °C", font=("Segoe UI", 10))

        hint_text = f"Normal {nmin:.1f}–{nmax:.1f} °C  |  Fever ≥ {fever:.1f} °C"
        site["hint"] = self.canvas.create_text(0, 0, anchor="s",
                        fill="#aaaaaa", text=hint_text, font=("Segoe UI", 8))
        self.canvas.itemconfigure(site["hint"], state="hidden")

        # Hover zone (repositioned in layout)
        hover = self.canvas.create_oval(0, 0, 0, 0, outline="", fill="", tags=("hover",))
        self.canvas.tag_bind(hover, "<Enter>", lambda e, h=site["hint"]: self.canvas.itemconfigure(h, state="normal"))
        self.canvas.tag_bind(hover, "<Leave>", lambda e, h=site["hint"]: self.canvas.itemconfigure(h, state="hidden"))
        site["hover"] = hover

        self.sites.append(site)

    def _relayout_sites(self):
        """Recompute absolute positions/sizes for all sites based on self.scale."""
        s = self.scale
        for site in self.sites:
            x = BODY_CX + site["dx"] * s
            y = BODY_CY + site["dy"] * s
            site["x"], site["y"] = x, y

            r_outer = site["r_outer_base"] * s
            r_inner = site["r_inner_base"] * s

            # Ring & disc
            self.canvas.coords(site["ring"], x - r_outer, y - r_outer, x + r_outer, y + r_outer)
            self.canvas.coords(site["disc"], x - r_inner, y - r_inner, x + r_inner, y + r_inner)

            # Labels: keep fonts constant, just reposition with generous spacing
            self.canvas.coords(site["label"], x, y + r_outer + 16)
            self.canvas.coords(site["value_text"], x, y + r_outer + 36)

            # Hint above the ring
            self.canvas.coords(site["hint"], x, y - r_outer - 18)

            # Hover target
            self.canvas.coords(site["hover"], x - r_outer, y - r_outer, x + r_outer, y + r_outer)

    # ───────── Simulation / Data ─────────
    def _read_site_target(self, site):
        # Gentle drift with rare fever spikes
        center = lerp(site["nmin"], site["nmax"], 0.58)
        site["target"] += 0.06 * (center - site["target"]) + random.uniform(-0.05, 0.05)
        if random.random() < 0.01 and site["name"] in ("Forehead", "Ear (Tymp.)", "Oral"):
            site["target"] = max(site["target"], site["fever"] + random.uniform(0.1, 0.6))
        site["target"] = clamp(site["target"], 32.0, 40.7)
        return site["target"]

    # ───────── Rendering ─────────
    def _status_color(self, site, tC):
        if tC >= site["fever"]:
            return COLOR_FEVER
        if tC >= site["nmax"] + 0.3:
            return COLOR_WARM
        if tC < site["nmin"] - 0.3:
            return COLOR_COOL
        return COLOR_NORMAL

    def _pulse_scale(self, site):
        site["pulse"] = (site["pulse"] + 0.18) % (2 * math.pi)
        return 1.0 + 0.06 * (0.5 + 0.5 * math.sin(site["pulse"]))

    def _render_site(self, site):
        tC_target = self._read_site_target(site)
        site["value"] += self.alpha * (tC_target - site["value"])
        tC = site["value"]

        # Color + pulse
        fill = self._status_color(site, tC)
        sx = 1.0
        if fill == COLOR_FEVER and self.chk_pulse.get():
            sx = self._pulse_scale(site)

        # Update disc radius and coords (scaled + pulsing)
        r_inner = site["r_inner_base"] * self.scale * sx
        x, y = site["x"], site["y"]
        self.canvas.coords(site["disc"], x - r_inner, y - r_inner, x + r_inner, y + r_inner)
        self.canvas.itemconfig(site["disc"], fill=fill)

        # Value text
        txt = f"{tC:0.1f} °C" if self.unit.get() == "C" else f"{c_to_f(tC):0.1f} °F"
        self.canvas.itemconfig(site["value_text"], text=txt)

        return tC

    def _update_loop(self):
        if self.running:
            vals = [self._render_site(s) for s in self.sites]
            if vals:
                cmin, cmax = min(vals), max(vals)
                txt = (f"Min {cmin:0.1f}°C   Max {cmax:0.1f}°C" if self.unit.get() == "C"
                       else f"Min {c_to_f(cmin):0.1f}°F   Max {c_to_f(cmax):0.1f}°F")
                self.canvas.itemconfig(self.readout_text, text=txt)

            now_str = time.strftime("%Y-%m-%d  %H:%M:%S")
            self.canvas.itemconfig(self.timestamp, text=now_str)

        self.after(self.tick_ms, self._update_loop)

    # ───────── Controls ─────────
    def _on_zoom(self, _val):
        self.scale = float(self.zoom_val.get())
        self.zoom_label.config(text=f"{int(self.scale*100):d} %")
        self._redraw_silhouette()
        self._relayout_sites()

    def _toggle_run(self):
        self.running = not self.running
        self.btn_toggle.config(text="▶︎ Resume" if not self.running else "⏸︎ Pause")

    def destroy(self):
        self.running = False
        super().destroy()

if __name__ == "__main__":
    HumanTempApp().mainloop()
