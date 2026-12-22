"""Dark, keyboard-accessible menu for the desktop pet."""
import tkinter as tk

WIDTH = 240
ROW = 32
BG = "#202438"
BORDER = "#414b68"
FG = "#eef3ff"
MUTED = "#a9b7d5"
HOVER = "#34415f"
ACCENT = "#88a9ff"
KEY = "#ff00ff"


def icon(canvas, name, x, y, color):
    def line(*points):
        coords = [v for i in range(0, len(points), 2) for v in (x+points[i], y+points[i+1])]
        canvas.create_line(*coords, fill=color, width=2, capstyle="round", joinstyle="round")
    def box(a, b, c, d):
        canvas.create_rectangle(x+a, y+b, x+c, y+d, outline=color, width=1)
    if name == "text":
        line(2, 12, 3, 5, 12, 1, 15, 4, 6, 13, 2, 14)
    elif name == "voice":
        for i, h in enumerate((4, 9, 14, 9, 4)):
            line(2+i*3, 8-h/2, 2+i*3, 8+h/2)
    elif name == "shot":
        box(1, 4, 15, 14)
        canvas.create_oval(x+5, y+6, x+11, y+12, outline=color, width=1)
        line(5, 4, 6, 2, 10, 2, 11, 4)
    elif name == "screen":
        box(1, 2, 15, 12)
        line(8, 12, 8, 15)
        line(4, 15, 12, 15)
    elif name == "aura":
        canvas.create_oval(x+1, y+1, x+15, y+15, outline=color, width=1)
        canvas.create_oval(x+5, y+5, x+11, y+11, outline=color, width=1)
    elif name == "background":
        box(1, 2, 15, 14)
        line(3, 11, 7, 7, 10, 10, 13, 7)
    elif name == "captions":
        box(1, 3, 15, 13)
        line(4, 8, 7, 8)
        line(9, 8, 12, 8)
    elif name == "headphones":
        canvas.create_arc(x+1, y+1, x+15, y+15, start=0, extent=180, style="arc", outline=color, width=2)
        line(2, 8, 2, 13, 5, 13, 5, 8)
        line(14, 8, 14, 13, 11, 13, 11, 8)
    elif name == "close":
        line(3, 3, 13, 13)
        line(13, 3, 3, 13)


class PetMenu:
    def __init__(self, parent, items, on_close):
        """Items are (icon, label, action, checked) or None for a separator."""
        self.items = items
        self.on_close = on_close
        self.window = tk.Toplevel(parent, bg=KEY)
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        background = KEY
        try:
            self.window.attributes("-transparentcolor", KEY)
        except tk.TclError:
            self.window.configure(bg=BG)
            background = BG
        self.rows = []
        y = 8
        for item in items:
            if item is None:
                y += 9
            else:
                self.rows.append((y, item))
                y += ROW
        self.height = y + 8
        self.canvas = tk.Canvas(self.window, width=WIDTH, height=self.height, bg=background,
                                highlightthickness=0)
        self.canvas.pack()
        self.canvas.create_polygon(12, 1, WIDTH-12, 1, WIDTH-1, 12, WIDTH-1, self.height-12,
            WIDTH-12, self.height-1, 12, self.height-1, 1, self.height-12, 1, 12,
            smooth=True, splinesteps=24, fill=BG, outline=BORDER, width=1)
        self.backgrounds = []
        for i, (top, item) in enumerate(self.rows):
            name, label, _, checked = item
            bg = self.canvas.create_rectangle(7, top, WIDTH-7, top+ROW-1, fill=BG, outline="")
            self.backgrounds.append(bg)
            icon(self.canvas, name, 17, top+8, MUTED)
            self.canvas.create_text(44, top+ROW/2, anchor="w", text=label, fill=FG, font=("Segoe UI", 10))
            if checked is not None:
                self.canvas.create_oval(WIDTH-27, top+10, WIDTH-15, top+22,
                                        fill=ACCENT if checked else BG, outline=ACCENT if checked else BORDER)
        y = 8
        for item in items:
            if item is None:
                self.canvas.create_line(15, y+4, WIDTH-15, y+4, fill=BORDER)
                y += 9
            else:
                y += ROW
        self.selected = -1
        self.canvas.bind("<Motion>", self.motion)
        self.canvas.bind("<Leave>", lambda event: self.select(-1))
        self.canvas.bind("<ButtonRelease-1>", self.click)
        self.window.bind("<Escape>", lambda event: self.close())
        self.window.bind("<Up>", lambda event: self.step(-1))
        self.window.bind("<Down>", lambda event: self.step(1))
        self.window.bind("<Return>", lambda event: self.activate(self.selected))
        self.window.bind("<FocusOut>", self.focus_out)

    def place(self, x, y):
        self.window.geometry(f"{WIDTH}x{self.height}+{x}+{y}")
        self.window.lift()
        self.window.focus_force()

    def select(self, index):
        if self.selected == index:
            return
        self.selected = index
        for i, bg in enumerate(self.backgrounds):
            self.canvas.itemconfigure(bg, fill=HOVER if i == index else BG)

    def motion(self, event):
        self.select(next((i for i, (y, _) in enumerate(self.rows) if y <= event.y < y+ROW), -1))

    def click(self, event):
        self.motion(event)
        self.activate(self.selected)

    def step(self, direction):
        if self.selected < 0:
            self.select(0 if direction > 0 else len(self.rows)-1)
        else:
            self.select((self.selected + direction) % len(self.rows))

    def activate(self, index):
        if index < 0:
            return
        action = self.rows[index][1][2]
        self.close()
        action()

    def focus_out(self, event):
        self.window.after(100, self.check_focus)

    def check_focus(self):
        try:
            if self.window.winfo_exists() and self.window.focus_get() not in (self.window, self.canvas):
                self.close()
        except tk.TclError:
            pass

    def close(self):
        if self.window.winfo_exists():
            self.window.destroy()
            self.on_close()
