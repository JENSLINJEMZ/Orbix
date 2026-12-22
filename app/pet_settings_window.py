"""Desktop settings for the shared companion."""
import json
import tkinter as tk
import urllib.error
import urllib.request

from PIL import Image, ImageTk

from .pet_assets import artwork, available_pets, select_pet, selected_pet
from .pet_preferences import pages, preferences, save_preferences

BG = "#17191e"
SIDEBAR = "#1d2027"
CARD = "#242831"
HOVER = "#2b303b"
LINE = "#343a46"
FG = "#f1f3f8"
MUTED = "#a2aaba"
ACCENT = "#91abff"
TINT = "#303e65"
FONT = "Segoe UI"


def round_box(canvas, x, y, right, bottom, radius, fill, outline=""):
    r = min(radius, (right-x)/2, (bottom-y)/2)
    points = (x+r,y, right-r,y, right,y, right,y+r, right,bottom-r,
              right,bottom, right-r,bottom, x+r,bottom, x,bottom,
              x,bottom-r, x,y+r, x,y)
    return canvas.create_polygon(points, smooth=True, splinesteps=24, fill=fill, outline=outline, width=1)


class SettingCard(tk.Canvas):
    """A keyboard-operable setting or companion choice."""
    def __init__(self, parent, title, description, kind, active, command, photo=None):
        super().__init__(parent, height=82, bg=BG, highlightthickness=0, takefocus=True, cursor="hand2")
        self.title, self.description, self.kind = title, description, kind
        self.active, self.command, self.photo = active, command, photo
        self.hover = self.focused = False
        self.bind("<Configure>", lambda event: self.paint())
        self.bind("<Enter>", lambda event: self.hovering(True))
        self.bind("<Leave>", lambda event: self.hovering(False))
        self.bind("<FocusIn>", lambda event: self.focused_as(True))
        self.bind("<FocusOut>", lambda event: self.focused_as(False))
        self.bind("<Button-1>", self.invoke)
        self.bind("<space>", self.invoke)
        self.bind("<Return>", self.invoke)

    def hovering(self, value):
        self.hover = value
        self.paint()

    def focused_as(self, value):
        self.focused = value
        self.paint()

    def invoke(self, event=None):
        self.focus_set()
        self.command()
        return "break"

    def set_active(self, value):
        self.active = value
        self.paint()

    def paint(self):
        width = max(100, self.winfo_width())
        self.delete("all")
        fill = HOVER if self.hover else CARD
        round_box(self, 1, 1, width-2, 80, 15, fill, ACCENT if self.focused else LINE)
        round_box(self, 13, 17, 59, 63, 12, TINT if self.active else SIDEBAR)
        if self.photo:
            self.create_image(36, 40, image=self.photo)
        else:
            color = ACCENT
            def line(*coords):
                self.create_line(*coords, fill=color, width=2, capstyle="round", joinstyle="round")
            if self.kind == "captions":
                self.create_rectangle(23, 29, 49, 49, outline=color, width=2)
                line(27, 36, 34, 36); line(38, 36, 45, 36)
                line(27, 42, 37, 42); line(41, 42, 45, 42)
            else:
                self.create_arc(23, 27, 49, 53, start=0, extent=180, style="arc", outline=color, width=2)
                line(24, 40, 24, 48, 29, 48, 29, 40)
                line(48, 40, 48, 48, 43, 48, 43, 40)
        self.create_text(72, 28, anchor="w", text=self.title, fill=FG, font=(FONT, 11, "bold"))
        self.create_text(72, 49, anchor="w", text=self.description, fill=MUTED, font=(FONT, 9),
                         width=max(50, width-145))
        if self.kind == "page":
            self.create_oval(width-36, 29, width-16, 49, outline=ACCENT if self.active else LINE,
                             fill=TINT if self.active else fill, width=2)
            if self.active:
                self.create_oval(width-30, 35, width-22, 43, fill=ACCENT, outline="")
        elif self.kind == "api":
            self.create_text(width-29, 40, text="Edit  ›", fill=ACCENT, font=(FONT, 9, "bold"))
        else:
            round_box(self, width-51, 29, width-13, 51, 11, ACCENT if self.active else LINE)
            x = width-25 if self.active else width-40
            self.create_oval(x-7, 33, x+7, 47, fill=BG if self.active else MUTED, outline="")


def open_settings(parent, on_change):
    window = tk.Toplevel(parent, bg=BG)
    window.title("ORBits settings")
    window.attributes("-topmost", True)
    window.transient(parent)
    window.geometry("730x470")
    window.minsize(630, 390)
    window.columnconfigure(1, weight=1)
    window.rowconfigure(0, weight=1)
    sidebar = tk.Frame(window, bg=SIDEBAR, width=176)
    sidebar.grid(row=0, column=0, sticky="ns")
    sidebar.pack_propagate(False)
    main = tk.Frame(window, bg=BG)
    main.grid(row=0, column=1, sticky="nsew", padx=24, pady=20)
    main.columnconfigure(0, weight=1)
    brand = tk.Canvas(sidebar, width=150, height=57, bg=SIDEBAR, highlightthickness=0)
    brand.pack(padx=13, pady=(17, 20))
    brand.create_oval(7, 10, 42, 45, fill=TINT, outline=ACCENT, width=1)
    brand.create_oval(14, 17, 35, 38, outline=ACCENT, width=2)
    brand.create_text(51, 27, text="ORBits", anchor="w", fill=FG, font=(FONT, 16, "bold"))
    tk.Label(sidebar, text="PREFERENCES", bg=SIDEBAR, fg=MUTED, font=(FONT, 8, "bold")).pack(anchor="w", padx=18)
    nav = tk.Frame(sidebar, bg=SIDEBAR)
    nav.pack(fill="x", padx=10, pady=8)
    tk.Label(sidebar, text="Saved on this device", bg=SIDEBAR, fg=MUTED,
             font=(FONT, 9)).pack(side="bottom", anchor="w", padx=18, pady=18)
    heading = tk.Label(main, bg=BG, fg=FG, font=(FONT, 22, "bold"), anchor="w")
    heading.grid(row=0, column=0, sticky="ew")
    subtitle = tk.Label(main, bg=BG, fg=MUTED, font=(FONT, 10), anchor="w", justify="left")
    subtitle.grid(row=1, column=0, sticky="ew", pady=(2, 15))
    area = tk.Frame(main, bg=BG)
    area.grid(row=2, column=0, sticky="nsew")
    viewport = tk.Canvas(area, bg=BG, highlightthickness=0)
    viewport.pack(side="left", fill="both", expand=True)
    scrollbar = tk.Scrollbar(area, orient="vertical", command=viewport.yview, width=8,
                             bg=LINE, troughcolor=BG, activebackground=MUTED, bd=0, highlightthickness=0)
    viewport.configure(yscrollcommand=scrollbar.set)
    body = tk.Frame(viewport, bg=BG)
    body_id = viewport.create_window(0, 0, anchor="nw", window=body)
    def resize(event=None):
        viewport.itemconfigure(body_id, width=viewport.winfo_width())
        viewport.configure(scrollregion=viewport.bbox("all"))
        if body.winfo_reqheight() > viewport.winfo_height():
            scrollbar.pack(side="right", fill="y")
        else:
            scrollbar.pack_forget()
    body.bind("<Configure>", resize)
    viewport.bind("<Configure>", resize)
    window.bind("<MouseWheel>", lambda event: viewport.yview_scroll(-int(event.delta / 120), "units"))
    main.rowconfigure(2, weight=1)
    footer = tk.Label(main, text="Changes save automatically", bg=BG, fg=MUTED, font=(FONT, 9), anchor="w")
    footer.grid(row=3, column=0, sticky="ew", pady=(10, 0))
    buttons = {}
    cards = []

    def saved():
        on_change()
        footer.configure(text="Saved")
        window.after(1800, lambda: footer.configure(text="Changes save automatically") if footer.winfo_exists() else None)

    def api_request(method, payload=None):
        port = int(__import__("os").environ.get("SCREEN_ASSISTANT_PORT", "8000"))
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/settings/gemini",
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={"Content-Type": "application/json"}, method=method)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return json.loads(response.read())
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise RuntimeError("Could not reach the local ORBits settings service.") from exc

    def edit_api():
        try:
            state = api_request("GET")
        except RuntimeError as exc:
            footer.configure(text=str(exc))
            return
        dialog = tk.Toplevel(window, bg=BG)
        dialog.title("Gemini API")
        dialog.attributes("-topmost", True)
        dialog.transient(window)
        dialog.resizable(False, False)
        dialog.grab_set()
        content = tk.Frame(dialog, bg=BG)
        content.pack(fill="both", expand=True, padx=20, pady=18)
        tk.Label(content, text="Gemini API key", bg=BG, fg=FG,
                 font=(FONT, 15, "bold")).pack(anchor="w")
        tk.Label(content, text="Your key stays on this device and is stored with ORBits settings.",
                 bg=BG, fg=MUTED, font=(FONT, 9), wraplength=360, justify="left").pack(anchor="w", pady=(3, 13))
        value = tk.StringVar()
        entry = tk.Entry(content, textvariable=value, show="•", bg=CARD, fg=FG, insertbackground=FG,
                         relief="flat", font=(FONT, 11), width=38)
        entry.pack(fill="x", ipady=8)
        entry.insert(0, "")
        reveal = tk.BooleanVar(value=False)
        tk.Checkbutton(content, text="Show key while typing", variable=reveal,
                       command=lambda: entry.configure(show="" if reveal.get() else "•"),
                       bg=BG, fg=MUTED, activebackground=BG, activeforeground=FG,
                       selectcolor=CARD, font=(FONT, 9)).pack(anchor="w", pady=(7, 4))
        state_label = tk.Label(content, text=("Saved key " + state["masked"] if state["configured"]
                                              else "No API key saved yet"),
                               bg=BG, fg=ACCENT if state["configured"] else MUTED, font=(FONT, 9))
        state_label.pack(anchor="w", pady=(2, 10))
        def save():
            if not value.get().strip():
                state_label.configure(text="Enter an API key first.", fg="#ff9c9c")
                return
            try:
                result = api_request("PUT", {"api_key": value.get().strip()})
            except (RuntimeError, urllib.error.HTTPError) as exc:
                state_label.configure(text="Could not save API key. Check the key and try again.", fg="#ff9c9c")
                return
            state_label.configure(text="Saved key " + result["masked"], fg=ACCENT)
            value.set("")
            footer.configure(text="Gemini API key saved")
            window.after(1600, lambda: dialog.destroy() if dialog.winfo_exists() else None)
        actions = tk.Frame(content, bg=BG)
        actions.pack(fill="x", pady=(8, 0))
        tk.Button(actions, text="Cancel", command=dialog.destroy, bg=CARD, fg=FG,
                  relief="flat", padx=12, pady=7).pack(side="right")
        tk.Button(actions, text="Save key", command=save, bg=ACCENT, fg=BG,
                  relief="flat", padx=13, pady=7, font=(FONT, 9, "bold")).pack(side="right", padx=(0, 7))
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.bind("<Return>", lambda event: save())
        entry.focus_set()

    def show(tab):
        for child in body.winfo_children():
            child.destroy()
        cards.clear()
        viewport.yview_moveto(0)
        for name, button in buttons.items():
            button.configure(bg=TINT if name == tab else SIDEBAR, fg=FG if name == tab else MUTED)
        heading.configure(text=tab)
        subtitle.configure(text="Personalize your desktop companion." if tab == "General"
                           else "Choose the companion shown on your desktop.")
        if tab == "General":
            values = preferences()
            for key, title, description in (
                ("captions", "Live captions", "Show replies beside your companion."),
                ("headphones", "Headphone mode", "Reduce microphone feedback during playback."),
            ):
                def change(k=key):
                    card = controls[k]
                    value = not card.active
                    save_preferences(**{k: value})
                    card.set_active(value)
                    saved()
                card = SettingCard(body, title, description, key, values[key], change)
                controls[key] = card
                card.pack(fill="x", pady=(0, 8))
            try:
                api_state = api_request("GET")
                api_description = ("Saved key " + api_state["masked"] if api_state["configured"]
                                   else "Add a Gemini API key to connect.")
                configured = api_state["configured"]
            except RuntimeError:
                api_description, configured = "Manage the key used for Gemini Live.", False
            api_card = SettingCard(body, "Gemini API", api_description, "api", configured, edit_api)
            api_card.pack(fill="x", pady=(0, 8))
        else:
            pets = available_pets()
            for page in pages():
                name = page["id"]
                photo = None
                try:
                    with Image.open(artwork(pets[name], "main")) as source:
                        image = source.convert("RGBA")
                    box = image.getchannel("A").getbbox()
                    if box:
                        image = image.crop(box)
                    image.thumbnail((38, 38), Image.Resampling.LANCZOS)
                    photo = ImageTk.PhotoImage(image, master=window)
                except (OSError, ValueError, TypeError):
                    pass
                def choose(n=name):
                    select_pet(n)
                    for item in cards:
                        item.set_active(item is card_by_name[n])
                    saved()
                card = SettingCard(body, page["label"], "Desktop companion", "page", name == selected_pet(), choose, photo)
                cards.append(card)
                card_by_name[name] = card
                card.pack(fill="x", pady=(0, 8))

    controls, card_by_name = {}, {}
    for name in ("General", "Pages"):
        button = tk.Button(nav, text=name, anchor="w", command=lambda n=name: show(n), bd=0,
                           relief="flat", activebackground=HOVER, activeforeground=FG,
                           font=(FONT, 11, "bold"), padx=14, pady=10, cursor="hand2")
        button.pack(fill="x", pady=3)
        buttons[name] = button
    window.bind("<Escape>", lambda event: window.destroy())
    show("General")
    window.lift()
    return window
