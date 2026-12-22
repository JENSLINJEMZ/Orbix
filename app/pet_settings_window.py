"""Desktop settings for the shared companion."""
import tkinter as tk

from PIL import Image, ImageTk

from .pet_assets import artwork, available_pets, select_pet, selected_pet
from .pet_preferences import pages, preferences, save_preferences

BG = "#202124"
PANEL = "#2b2d31"
FG = "#f1f3f4"
MUTED = "#adb2bc"
ACCENT = "#8aaaff"


def open_settings(parent, on_change):
    window = tk.Toplevel(parent, bg=BG)
    window.title("ORBits settings")
    window.attributes("-topmost", True)
    window.geometry("520x390")
    window.minsize(460, 330)
    window.transient(parent)
    tabs = tk.Frame(window, bg=BG)
    tabs.pack(fill="x", padx=18, pady=(16, 8))
    tk.Label(tabs, text="Settings", bg=BG, fg=FG, font=("Segoe UI", 17, "bold")).pack(anchor="w")
    nav = tk.Frame(window, bg=BG)
    nav.pack(fill="x", padx=18)
    body = tk.Frame(window, bg=BG)
    body.pack(fill="both", expand=True, padx=18, pady=12)
    buttons = {}
    images = []

    def show(tab):
        for child in body.winfo_children():
            child.destroy()
        images.clear()
        for name, button in buttons.items():
            button.configure(fg=ACCENT if name == tab else MUTED)
        if tab == "General":
            values = preferences()
            for key, label in (("captions", "Live captions"), ("headphones", "Headphone mode")):
                var = tk.BooleanVar(window, value=values[key])
                def change(k=key, v=var):
                    save_preferences(**{k: v.get()})
                    on_change()
                control = tk.Checkbutton(body, text=label, variable=var, command=change, bg=BG, fg=FG,
                    activebackground=BG, activeforeground=FG, selectcolor=PANEL, font=("Segoe UI", 11))
                control.variable = var
                control.pack(anchor="w", pady=8)
        else:
            tk.Label(body, text="Choose the companion shown on your desktop.", bg=BG, fg=MUTED,
                     font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 8))
            selected = tk.StringVar(window, value=selected_pet() or "")
            pets = available_pets()
            for page in pages():
                name = page["id"]
                row = tk.Frame(body, bg=PANEL)
                row.pack(fill="x", pady=3)
                path = artwork(pets[name], "main")
                if path:
                    try:
                        with Image.open(path) as source:
                            image = source.convert("RGBA")
                        box = image.getchannel("A").getbbox()
                        if box:
                            image = image.crop(box)
                        image.thumbnail((40, 40), Image.Resampling.LANCZOS)
                        photo = ImageTk.PhotoImage(image, master=window)
                        images.append(photo)
                        tk.Label(row, image=photo, bg=PANEL).pack(side="left", padx=8, pady=4)
                    except (OSError, ValueError):
                        pass
                def choose():
                    select_pet(selected.get())
                    on_change()
                tk.Radiobutton(row, text=page["label"], value=name, variable=selected, command=choose,
                    bg=PANEL, fg=FG, activebackground=PANEL, activeforeground=FG, selectcolor=BG,
                    font=("Segoe UI", 11)).pack(side="left", padx=8)
            body.selection = selected

    for name in ("General", "Pages"):
        button = tk.Button(nav, text=name, command=lambda n=name: show(n), bg=BG, relief="flat",
                           activebackground=PANEL, activeforeground=FG, font=("Segoe UI", 10, "bold"))
        button.pack(side="left", padx=(0, 10))
        buttons[name] = button
    window.bind("<Escape>", lambda event: window.destroy())
    show("General")
    window.lift()
    return window
