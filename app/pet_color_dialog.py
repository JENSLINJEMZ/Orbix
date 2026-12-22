"""Color picker for the desktop pet's appearance."""
import tkinter as tk
from tkinter import colorchooser

from .pet_appearance import BACKGROUND_PRESETS, PRESETS, read_aura, read_background, save_aura, save_background


def edit_color(parent, kind):
    presets = PRESETS if kind == "aura" else BACKGROUND_PRESETS
    read = read_aura if kind == "aura" else read_background
    save = save_aura if kind == "aura" else save_background
    title = "Edit aura" if kind == "aura" else "Edit background"
    window = tk.Toplevel(parent, bg="#202124")
    window.title(title)
    window.attributes("-topmost", True)
    window.resizable(False, False)
    window.transient(parent)

    def apply(color):
        save(color)
        window.destroy()

    def custom():
        current = read() or "#252529"
        _, color = colorchooser.askcolor(color=current, parent=window, title=title)
        if color:
            apply(color)

    tk.Label(window, text=title, bg="#202124", fg="#f1f3f4",
             font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=16, pady=(14, 4))
    tk.Label(window, text="Choose a color or turn it off.", bg="#202124", fg="#b4b7be",
             font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(0, 10))
    for name, color in presets.items():
        row = tk.Frame(window, bg="#202124")
        row.pack(fill="x", padx=16, pady=2)
        if color:
            tk.Label(row, bg=color, width=3).pack(side="left", fill="y", padx=(0, 8))
        else:
            tk.Label(row, text="—", bg="#303238", fg="#b4b7be", width=3).pack(side="left", fill="y", padx=(0, 8))
        tk.Button(row, text=name, anchor="w", command=lambda c=color: apply(c),
                  bg="#303238", fg="#f1f3f4", activebackground="#41434a",
                  activeforeground="#ffffff", relief="flat", width=17).pack(side="left")
    tk.Button(window, text="Custom color…", command=custom, bg="#303238", fg="#f1f3f4",
              activebackground="#41434a", activeforeground="#ffffff", relief="flat").pack(fill="x", padx=16, pady=(10, 14))
    window.bind("<Escape>", lambda event: window.destroy())
    window.update_idletasks()
    x = min(max(0, parent.winfo_rootx()), max(0, parent.winfo_screenwidth() - window.winfo_reqwidth()))
    y = min(max(0, parent.winfo_rooty() + 30), max(0, parent.winfo_screenheight() - window.winfo_reqheight()))
    window.geometry(f"+{x}+{y}")
    window.lift()
