# human_temp_meter_spacious.py
# Human Multi‑Point Temperature Meter (Animated) — roomy canvas & margins

import tkinter as tk
from tkinter import ttk
import random, time, math

# ========================= Layout & Style =========================
# Canvas size and margins (tweak these to get more / less space)
CANVAS_W, CANVAS_H = 720, 760
MARGIN_L, MARGIN_R, MARGIN_T, MARGIN_B = 70, 70, 80, 90  # left, right, top, bottom padding

BG = "#0f1117"

# Body anchor (center of torso) — placed using margins so it auto-centers nicely
BODY_CX = (MARGIN_L + (CANVAS_W - MARGIN_R)) // 2
BODY_CY = MARGIN_T + 160  # push body down from top margin; increase to add more space above

# Body proportions (increase to make silhouette bigger)
TORSO_W, TORSO_H = 120, 210
HEAD_R = 28
ARM_REACH = 110
LEG_DROP = 120

# Temperatures color logic
COLOR_COOL   = "#1fa3ff"
COLOR_NORMAL = "#2ecc71"
COLOR_WARM   = "#f6c343"
COLOR_FEVER  = "#ff5a5a"

def c_to_f(c): return c * 9/5 + 32
def lerp(a, b, t): return a + (b - a) * t
def clamp(x, a, b): return max(a, min(b, x))

# ========================= Default Sites (4–6) =========================
# Positions are offsets from BODY_CX/BODY_CY so they adapt to margins.
SITES_DEFAULT = [
    # name, (dx, dy) relative to body center, normal_min_C, normal_max_C, fever_C
    ("Forehead",      (0,  -110), 36.0, 37.2, 38.0),
    ("Ear (Tymp.)",   (+40, -115), 36.1, 37.8, 38.3),
    ("Oral",          (0,   -55),  36.1, 37.2, 38.0),
    ("Axilla",        (-55, -15),  35.5, 37.0, 37.8),
    ("Rectal",        (0,   +80),  36.6, 37.9, 38.5),
    ("Skin",          (+55, +20),  33.0, 36.0, 37.5),
]
# Comment out two lines above if you want only 4 points.

class HumanTempApp(tk.Tk):
    def __init__(self, sites=SITES_DEFAULT):
        super().__init__()
        self.title("Human Multi‑Point Temperature Meter (Spacious)")
        # Window width adds space for a control panel on the right:
        panel_w = 280
        self.geometry(f"{CANVAS_W + panel_w}x{CANVAS_H + 20}")
        self.minsize(CANVAS_W + panel_w, CANVAS_H + 20)

        # State
        self.running = True
        self.unit = tk.StringVar(value="C")
        self.alpha = 0.15
        self.tick_ms = 300

        # UI
        self._build_ui(panel_w)

        # Sites
        self.sites = []
        for name, (dx, dy), nmin, nmax, fever in sites:
            x = BODY_CX + dx
            y = BODY_CY + dy
            self._add_site(name, (x, y), nmin, nmax, fever)

        # Silhouette
        self._draw_silhouette()

        self.after(self.tick_ms, self._update_loop)

    # ---------------- UI ----------------
    def _build_ui(self, panel_w):
        root = ttk.Frame(self, padding=10)
        root.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(
            root, width=CANVAS_W, height=CANVAS_H, bg=BG, highlightthickness=0
        )
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        panel = ttk.Frame(root, width=panel_w)
        panel.grid(row=0, column=1, sticky="n")
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)

        ttk.Label(panel, text="Controls", font=("Segoe UI", 13, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.btn_toggle = ttk.Button(panel, text="⏸︎ Pause", command=self._toggle_run)
        self.btn_toggle.grid(row=1, column=0, sticky="ew", pady=4)

        unit_box = ttk.LabelFrame(panel, text="Units")
        unit_box.grid(row=2, column=0, sticky="ew", pady=8)
        ttk.Radiobutton(unit_box, text="°C", value="C", variable=self.unit).grid(row=0, column=0, padx=6, pady=4, sticky="w")
        ttk.Radiobutton(unit_box, text="°F", value="F", variable=self.unit).grid(row=0, column=1, padx=6, pady=4, sticky="w")

        self.chk_pulse = tk.BooleanVar(value=True)
        ttk.Checkbutton(panel, text="Pulse on fever", variable=self.chk_pulse).grid(row=3, column=0, sticky="w", pady=4)

        # Margin tuner (live) if you want to play with spacing:
        ttk.Separator(panel).grid(row=4, column=0, sticky="ew", pady=10)
        ttk.Label(panel, text="Tips", font=("Segoe UI", 11, "bold")).grid(row=5, column=0, sticky="w")
        notes = (
            "• Canvas & margins enlarged.\n"
            "• Sites anchored to body center.\n"
            "• Edit CANVAS_* and MARGIN_* at the top\n"
            "  to create more/less space."
        )
        ttk.Label(panel, text=notes, justify="left").grid(row=6, column=0, sticky="w", pady=(4, 8))

        ttk.Button(panel, text="Quit", command=self.destroy).grid(row=7, column=0, sticky="ew", pady=(10, 0))

        # Header & readouts
        self.canvas.create_text(
            MARGIN_L, MARGIN_T - 36, anchor="nw", fill="#e0e0e0",
            text="Human Temperature Meter", font=("Segoe UI", 18, "bold")
        )
        self.readout_text = self.canvas.create_text(
            CANVAS_W - MARGIN_R, MARGIN_T - 32, anchor="ne",
            fill="#eeeeee", text="—", font=("Segoe UI", 14, "bold")
        )

        # Timestamp with ample space from the shapes
        self.timestamp = self.canvas.create_text(
            CANVAS_W // 2, CANVAS_H - MARGIN_B + 28,  # lives inside bottom margin
            anchor="s", fill="#bbbbbb", font=("Segoe UI", 11, "italic"), text=""
        )

        # Decorative inner safe-area rectangle (optional; comment out if not needed)
        # self.canvas.create_rectangle(
        #     MARGIN_L, MARGIN_T, CANVAS_W - MARGIN_R, CANVAS_H - MARGIN_B,
        #     outline="#20232a"
        # )

    # ---------------- Silhouette ----------------
    def _draw_silhouette(self):
        cx, cy = BODY_CX, BODY_CY

        # Torso outline (rounded capsule)
        torso_top = cy - TORSO_H//2
        torso_bot = cy + TORSO_H//2
        self.canvas.create_oval(cx - TORSO_W//2, torso_top - 30, cx + TORSO_W//2, torso_top + 30,
                                outline="#e0e0e0", width=2)
        self.canvas.create_rectangle(cx - (TORSO_W//2 - 6), torso_top + 10,
                                     cx + (TORSO_W//2 - 6), torso_bot - 10,
                                     outline="#e0e0e0", width=2)

        # Head
        self.canvas.create_oval(cx - HEAD_R, torso_top - 2*HEAD_R - 6,
                                cx + HEAD_R, torso_top - 6,
                                outline="#e0e0e0", width=2)

        # Arms
        self.canvas.create_line(cx - TORSO_W//2, cy - 10, cx - ARM_REACH, cy + 45,
                                fill="#e0e0e0", width=2)
        self.canvas.create_line(cx + TORSO_W//2, cy - 10, cx + ARM_REACH, cy + 45,
                                fill="#e0e0e0", width=2)

        # Legs
        self.canvas.create_line(cx - 18, torso_bot, cx - 36, torso_bot + LEG_DROP,
                                fill="#e0e0e0", width=2)
        self.canvas.create_line(cx + 18, torso_bot, cx + 36, torso_bot + LEG_DROP,
                                fill="#e0e0e0", width=2)

    # ---------------- Sites ----------------
    def _add_site(self, name, pos, nmin, nmax, fever):
        x, y = pos
        r_outer, r_inner = 24, 18

        # Static ring
        ring = self.canvas.create_oval(x - r_outer, y - r_outer, x + r_outer, y + r_outer,
                                       outline="#3a3a42", width=4)

        # Dynamic disc
        disc = self.canvas.create_oval(x - r_inner, y - r_inner, x + r_inner, y + r_inner,
                                       outline="", fill=COLOR_NORMAL)

        # Labels placed with extra spacing away from the disc
        label = self.canvas.create_text(x, y + r_outer + 16, anchor="n", fill="#dddddd",
                                        text=name, font=("Segoe UI", 11, "bold"))
        value_text = self.canvas.create_text(x, y + r_outer + 36, anchor="n", fill="#cfcfcf",
                                             text="--.- °C", font=("Segoe UI", 10))

        hint_text = f"Normal {nmin:.1f}–{nmax:.1f} °C  |  Fever ≥ {fever:.1f} °C"
        hint = self.canvas.create_text(x, y - r_outer - 18, anchor="s", fill="#aaaaaa",
                                       text=hint_text, font=("Segoe UI", 8))
        self.canvas.itemconfigure(hint, state="hidden")

        hover = self.canvas.create_oval(x - r_outer, y - r_outer, x + r_outer, y + r_outer,
                                        outline="", fill="", tags=("hover",))
        self.canvas.tag_bind(hover, "<Enter>", lambda e, h=hint: self.canvas.itemconfigure(h, state="normal"))
        self.canvas.tag_bind(hover, "<Leave>", lambda e, h=hint: self.canvas.itemconfigure(h, state="hidden"))

        site = {
            "name": name, "x": x, "y": y,
            "disc": disc, "label": label, "value_text": value_text, "ring": ring,
            "nmin": nmin, "nmax": nmax, "fever": fever,
            "value": lerp(nmin, nmax, 0.55), "target": lerp(nmin, nmax, 0.55),
            "pulse": 0.0
        }
        self.sites.append(site)

    # ---------------- Data / Simulation ----------------
    def _read_site_target(self, site):
        # Simulate a gentle drift around a slightly warm center
        center = lerp(site["nmin"], site["nmax"], 0.58)
        site["target"] += 0.06 * (center - site["target"]) + random.uniform(-0.05, 0.05)

        # Rare fever spike
        if random.random() < 0.01 and site["name"] in ("Forehead", "Ear (Tymp.)", "Oral"):
            site["target"] = max(site["target"], site["fever"] + random.uniform(0.1, 0.6))

        site["target"] = clamp(site["target"], 32.0, 40.7)
        return site["target"]

    # ---------------- Rendering ----------------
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

        fill = self._status_color(site, tC)
        sx = 1.0
        if fill == COLOR_FEVER and self.chk_pulse.get():
            sx = self._pulse_scale(site)

        x, y = site["x"], site["y"]
        r = 18 * sx
        self.canvas.coords(site["disc"], x - r, y - r, x + r, y + r)
        self.canvas.itemconfig(site["disc"], fill=fill)

        if self.unit.get() == "C":
            txt = f"{tC:0.1f} °C"
        else:
            txt = f"{c_to_f(tC):0.1f} °F"
        self.canvas.itemconfig(site["value_text"], text=txt)

        return tC

    def _update_loop(self):
        if self.running:
            vals = [self._render_site(s) for s in self.sites]

            if vals:
                cmin, cmax = min(vals), max(vals)
                if self.unit.get() == "C":
                    txt = f"Min {cmin:0.1f}°C   Max {cmax:0.1f}°C"
                else:
                    txt = f"Min {c_to_f(cmin):0.1f}°F   Max {c_to_f(cmax):0.1f}°F"
                self.canvas.itemconfig(self.readout_text, text=txt)

            now_str = time.strftime("%Y-%m-%d  %H:%M:%S")
            self.canvas.itemconfig(self.timestamp, text=now_str)

        self.after(self.tick_ms, self._update_loop)

    # ---------------- Controls ----------------
    def _toggle_run(self):
        self.running = not self.running
        self.btn_toggle.config(text="▶︎ Resume" if not self.running else "⏸︎ Pause")

    def destroy(self):
        self.running = False
        super().destroy()

if __name__ == "__main__":
    HumanTempApp().mainloop()
