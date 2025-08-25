# multi_thermometer.py
import tkinter as tk
import random, time

class MultiThermometerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Multi Thermometer Dashboard")
        self.geometry("600x400")
        self.minsize(600, 400)

        self.canvas = tk.Canvas(self, width=600, height=360, bg="#f0f0f0")
        self.canvas.pack(fill="both", expand=True)

        # Define thermometers (x positions, min/max, color)
        self.thermos = [
            {"x": 120, "min": 0, "max": 120, "color": "red",    "value": 40},
            {"x": 300, "min": 0, "max": 60,  "color": "purple", "value": 20},
            {"x": 480, "min": 0, "max": 100, "color": "green",  "value": 35},
        ]

        self.tube_top = 40
        self.tube_bottom = 280
        self.tube_w = 30
        self.bulb_r = 28

        # Draw static parts
        self.draw_static()

        # Timestamp
        self.timestamp_text = self.canvas.create_text(
            300, 350, text="", anchor="center", fill="black", font=("Segoe UI", 12, "italic")
        )

        # Update loop
        self.update_loop()

    def draw_static(self):
        for t in self.thermos:
            x = t["x"]
            # Tube
            self.canvas.create_rectangle(
                x - self.tube_w//2, self.tube_top,
                x + self.tube_w//2, self.tube_bottom,
                outline="black", width=2
            )
            # Bulb
            self.canvas.create_oval(
                x - self.bulb_r, self.tube_bottom - self.bulb_r//2,
                x + self.bulb_r, self.tube_bottom + self.bulb_r*1.5,
                outline="black", width=2
            )
            # Scale
            for val in range(t["min"], t["max"]+1, 10):
                frac = (val - t["min"]) / (t["max"] - t["min"])
                y = self.tube_bottom - frac*(self.tube_bottom - self.tube_top)
                self.canvas.create_line(x + self.tube_w//2 + 2, y, x + self.tube_w//2 + 12, y)
                self.canvas.create_text(x + self.tube_w//2 + 20, y, text=str(val), anchor="w")

            # Mercury (dynamic)
            t["mercury"] = self.canvas.create_rectangle(
                x - self.tube_w//2 + 3, self.tube_bottom,
                x + self.tube_w//2 - 3, self.tube_bottom,
                fill=t["color"], outline=""
            )
            t["bulb_fill"] = self.canvas.create_oval(
                x - self.bulb_r + 4, self.tube_bottom - self.bulb_r//2 + 4,
                x + self.bulb_r - 4, self.tube_bottom + self.bulb_r*1.5 - 4,
                fill=t["color"], outline=""
            )
            # Value text
            t["label"] = self.canvas.create_text(x, self.tube_bottom + 55, text="-- °C", font=("Segoe UI", 12, "bold"))

    def update_loop(self):
        for t in self.thermos:
            # Simulate random changes
            t["value"] += random.uniform(-2, 2)
            t["value"] = max(t["min"], min(t["max"], t["value"]))

            # Update mercury
            frac = (t["value"] - t["min"]) / (t["max"] - t["min"])
            y = self.tube_bottom - frac*(self.tube_bottom - self.tube_top)
            self.canvas.coords(t["mercury"],
                t["x"] - self.tube_w//2 + 3, y,
                t["x"] + self.tube_w//2 - 3, self.tube_bottom
            )
            # Update text
            self.canvas.itemconfig(t["label"], text=f"{t['value']:.1f} °C")

        # Timestamp
        now = time.strftime("%Y-%m-%d  %H:%M:%S")
        self.canvas.itemconfig(self.timestamp_text, text=now)

        self.after(1000, self.update_loop)

if __name__ == "__main__":
    MultiThermometerApp().mainloop()
