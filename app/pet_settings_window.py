"""Borderless, shared native settings window for the ORBits companion."""
import json
import logging
import os
import tkinter as tk
import urllib.error
import urllib.request

from PIL import Image, ImageTk
import math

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


class DarkScrollbar(tk.Canvas):
    """Compact canvas scrollbar that follows the settings dark theme."""
    def __init__(self, parent, command):
        super().__init__(parent, width=12, bg=BG, highlightthickness=0, bd=0,
                         cursor="hand2")
        self.command = command
        self.first, self.last = 0.0, 1.0
        self.thumb_top, self.thumb_height = 0.0, 0.0
        self.drag_offset = None
        self.hovered = False
        self.bind("<Configure>", self.redraw)
        self.bind("<Enter>", self.on_enter)
        self.bind("<Leave>", self.on_leave)
        self.bind("<Button-1>", self.on_press)
        self.bind("<B1-Motion>", self.on_drag)
        self.bind("<ButtonRelease-1>", self.on_release)

    def set(self, first, last):
        self.first, self.last = float(first), float(last)
        self.redraw()

    def redraw(self, event=None):
        self.delete("all")
        height = self.winfo_height()
        if height <= 1 or self.last - self.first >= .999:
            return
        track_top, track_height = 3, max(1, height - 6)
        self.thumb_height = max(28, track_height * (self.last - self.first))
        self.thumb_height = min(track_height, self.thumb_height)
        self.thumb_top = track_top + (track_height - self.thumb_height) * self.first / max(.001, 1-(self.last-self.first))
        shade = ACCENT if self.hovered else "#525b6c"
        round_box(self, 3, self.thumb_top, 10, self.thumb_top + self.thumb_height,
                  4, shade)

    def on_enter(self, event=None):
        self.hovered = True
        self.redraw()

    def on_leave(self, event=None):
        self.hovered = False
        self.redraw()

    def fraction_at(self, y):
        track_height = max(1, self.winfo_height() - 6)
        return max(0.0, min(1.0, (y - 3) / track_height))

    def on_press(self, event):
        if self.thumb_top <= event.y <= self.thumb_top + self.thumb_height:
            self.drag_offset = event.y - self.thumb_top
        else:
            self.command("moveto", self.fraction_at(event.y))
            self.drag_offset = self.thumb_height / 2

    def on_drag(self, event):
        if self.drag_offset is None:
            return
        track_height = max(1, self.winfo_height() - 6)
        usable = max(1, track_height - self.thumb_height)
        top = max(3, min(3 + usable, event.y - self.drag_offset))
        self.command("moveto", (top - 3) / usable)

    def on_release(self, event=None):
        self.drag_offset = None


class SettingCard(tk.Canvas):
    """A keyboard-operable setting or companion choice."""
    _gradient_source = None
    _backdrop_cache = {}

    def __init__(self, parent, title, description, kind, active, command, photo=None, brand_logo=None):
        self.height = 170 if kind == "page" else 72
        super().__init__(parent, height=self.height, bg=BG, highlightthickness=0, takefocus=True, cursor="hand2")
        self.title, self.description, self.kind = title, description, kind
        self.active, self.command, self.photo, self.brand_logo = active, command, photo, brand_logo
        self.backdrop = None
        self.backdrop_size = None
        self.hover = self.focused = False
        self.paint_job = None
        self.bind("<Configure>", self.schedule_paint)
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

    def preview_background(self, width, height):
        size = (max(32, ((width + 31) // 32) * 32), max(1, height))
        backdrop = self._backdrop_cache.get(size)
        if backdrop is None:
            if self._gradient_source is None:
                source_size = (512, 106)
                image = Image.new("RGB", source_size)
                pixels = image.load()
                cx, cy = (source_size[0]-1)/2, (source_size[1]-1)/2
                radius = math.sqrt(cx*cx + cy*cy) or 1
                outer, inner = (31, 35, 45), (53, 65, 101)
                for y in range(source_size[1]):
                    for x in range(source_size[0]):
                        strength = max(0.0, 1 - math.sqrt((x-cx)**2 + (y-cy)**2)/radius) ** 1.7
                        pixels[x, y] = tuple(round(a+(b-a)*strength) for a,b in zip(outer, inner))
                self._gradient_source = image
            image = self._gradient_source.resize(size, Image.Resampling.BILINEAR).convert("RGBA")
            from PIL import ImageDraw
            mask = Image.new("L", size)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0]-1, size[1]-1), radius=12, fill=255)
            image.putalpha(mask)
            backdrop = ImageTk.PhotoImage(image, master=self)
            self._backdrop_cache[size] = backdrop
            while len(self._backdrop_cache) > 24:
                self._backdrop_cache.pop(next(iter(self._backdrop_cache)))
        self.backdrop = backdrop
        self.backdrop_size = size
        return backdrop

    def schedule_paint(self, event=None):
        if self.paint_job:
            try:
                self.after_cancel(self.paint_job)
            except tk.TclError:
                pass
        self.paint_job = self.after(32, self.finish_scheduled_paint)

    def finish_scheduled_paint(self):
        self.paint_job = None
        self.paint()

    def paint(self):
        if self.paint_job:
            try:
                self.after_cancel(self.paint_job)
            except tk.TclError:
                pass
            self.paint_job = None
        width = max(100, self.winfo_width())
        height = self.height
        self.delete("all")
        fill = HOVER if self.hover else CARD
        if self.kind == "page":
            border = ACCENT if self.active or self.focused else LINE
            round_box(self, 1, 1, width-2, height-2, 15, fill, border)
            preview_width = max(20, width-16)
            preview_height = 106
            self.create_image(8, 8, anchor="nw",
                              image=self.preview_background(preview_width, preview_height))
            if self.photo:
                self.create_image(width/2, 61, image=self.photo)
            if self.brand_logo:
                # A quiet white tile preserves each supplied brand mark's native ink.
                self.create_image(26, 87, image=self.brand_logo)
            self.create_text(13, 130, anchor="w", text=self.title, fill=FG, font=(FONT, 11, "bold"))
            self.create_text(13, 151, anchor="w", text=self.description, fill=MUTED, font=(FONT, 9))
            self.create_oval(width-32, 16, width-16, 32,
                             outline=ACCENT if self.active else "#81858e",
                             fill=TINT if self.active else "#303238", width=1)
            if self.active:
                self.create_oval(width-28, 20, width-20, 28, fill=ACCENT, outline="")
            return
        round_box(self, 1, 1, width-2, height-2, 14, fill, ACCENT if self.focused else LINE)
        round_box(self, 13, 14, 55, height-14, 11, TINT)
        if self.kind == "api":
            self.create_oval(25, height/2-5, 35, height/2+5, outline=ACCENT, width=2)
            self.create_line(33, height/2-3, 45, height/2-14, fill=ACCENT, width=2)
            self.create_line(39, height/2-9, 43, height/2-5, fill=ACCENT, width=2)
            self.create_line(43, height/2-13, 47, height/2-9, fill=ACCENT, width=2)
        elif self.kind == "captions":
            self.create_rectangle(23, height/2-10, 45, height/2+10, outline=ACCENT, width=1.5)
            self.create_line(27, height/2-4, 33, height/2-4, fill=ACCENT, width=1.5)
            self.create_line(36, height/2-4, 42, height/2-4, fill=ACCENT, width=1.5)
            self.create_line(27, height/2+3, 38, height/2+3, fill=ACCENT, width=1.5)
        else:
            self.create_arc(23, height/2-13, 45, height/2+9, start=0, extent=180,
                            style="arc", outline=ACCENT, width=2)
            self.create_line(24, height/2-1, 24, height/2+8, 29, height/2+8, 29, height/2-1,
                            fill=ACCENT, width=2)
            self.create_line(44, height/2-1, 44, height/2+8, 39, height/2+8, 39, height/2-1,
                            fill=ACCENT, width=2)
        self.create_text(70, height/2-7, anchor="w", text=self.title, fill=FG, font=(FONT, 11, "bold"))
        self.create_text(70, height/2+11, anchor="w", text=self.description, fill=MUTED, font=(FONT, 9),
                         width=max(50, width-205))
        if self.kind == "api":
            label = "Update key" if self.active else "Add key"
            round_box(self, width-104, height/2-16, width-14, height/2+16, 9, TINT, "#536a9e")
            self.create_text(width-59, height/2, text=label, fill=FG, font=(FONT, 9, "bold"))
        else:
            round_box(self, width-51, height/2-11, width-13, height/2+11, 11,
                      ACCENT if self.active else "#3b414b", ACCENT if self.active else "#49515e")
            x = width-25 if self.active else width-40
            self.create_oval(x-7, height/2-7, x+7, height/2+7,
                             fill=BG if self.active else MUTED, outline="")


def open_settings(parent, on_change):
    window = tk.Toplevel(parent, bg=LINE)
    window.title("ORBits settings")
    window.overrideredirect(True)
    window.attributes("-topmost", True)
    window.geometry("760x462")
    window.minsize(650, 410)
    shell = tk.Frame(window, bg=BG, highlightthickness=1, highlightbackground=LINE)
    shell.pack(fill="both", expand=True)
    shell.columnconfigure(1, weight=1)
    shell.rowconfigure(0, weight=1)
    sidebar = tk.Frame(shell, bg=SIDEBAR, width=178)
    sidebar.grid(row=0, column=0, sticky="ns")
    sidebar.pack_propagate(False)
    main = tk.Frame(shell, bg=BG)
    main.grid(row=0, column=1, sticky="nsew", padx=26, pady=(21, 15))
    main.columnconfigure(0, weight=1)
    main.rowconfigure(2, weight=1)

    brand = tk.Canvas(sidebar, width=150, height=45, bg=SIDEBAR, highlightthickness=0)
    brand.pack(padx=13, pady=(20, 20))
    brand.create_oval(7, 5, 42, 40, fill=TINT, outline=ACCENT, width=1)
    brand.create_oval(14, 12, 35, 33, outline=ACCENT, width=2)
    brand.create_oval(21, 19, 28, 26, fill=ACCENT, outline="")
    brand.create_text(51, 22, text="ORBits", anchor="w", fill=FG, font=(FONT, 16, "bold"))
    tk.Label(sidebar, text="PREFERENCES", bg=SIDEBAR, fg=MUTED,
             font=(FONT, 8, "bold")).pack(anchor="w", padx=20, pady=(1, 3))
    nav = tk.Frame(sidebar, bg=SIDEBAR)
    nav.pack(fill="x", padx=11, pady=2)
    local = tk.Frame(sidebar, bg=SIDEBAR)
    local.pack(side="bottom", anchor="w", padx=20, pady=19)
    tk.Label(local, text="●", bg=SIDEBAR, fg="#76cba3", font=(FONT, 9)).pack(side="left", padx=(0, 6))
    tk.Label(local, text="Local preferences", bg=SIDEBAR, fg=MUTED,
             font=(FONT, 8)).pack(side="left")

    header = tk.Frame(main, bg=BG)
    header.grid(row=0, column=0, sticky="ew")
    header.columnconfigure(0, weight=1)
    labels = tk.Frame(header, bg=BG)
    labels.grid(row=0, column=0, sticky="w")
    tk.Label(labels, text="WORKSPACE SETTINGS", bg=BG, fg=ACCENT,
             font=(FONT, 8, "bold")).pack(anchor="w", pady=(0, 3))
    tk.Label(labels, text="Settings", bg=BG, fg=FG,
             font=(FONT, 21, "bold")).pack(anchor="w")
    close = tk.Canvas(header, width=34, height=34, bg=BG, highlightthickness=0, cursor="hand2")
    round_box(close, 1, 1, 33, 33, 9, CARD, LINE)
    close.create_text(17, 17, text="×", fill=MUTED, font=(FONT, 15))
    close.grid(row=0, column=1, sticky="ne")
    close.bind("<Button-1>", lambda event: window.destroy())
    close.bind("<Enter>", lambda event: close.itemconfigure(1, fill=HOVER))
    close.bind("<Leave>", lambda event: close.itemconfigure(1, fill=CARD))
    rule = tk.Frame(main, bg=LINE, height=1)
    rule.grid(row=1, column=0, sticky="ew", pady=(11, 9))

    area = tk.Frame(main, bg=BG)
    area.grid(row=2, column=0, sticky="nsew")
    viewport = tk.Canvas(area, bg=BG, highlightthickness=0)
    viewport.pack(side="left", fill="both", expand=True)
    scrollbar = DarkScrollbar(area, viewport.yview)
    viewport.configure(yscrollcommand=scrollbar.set)
    body = tk.Frame(viewport, bg=BG)
    body_id = viewport.create_window(0, 0, anchor="nw", window=body)

    def resize(event=None):
        viewport.itemconfigure(body_id, width=viewport.winfo_width())
        viewport.configure(scrollregion=viewport.bbox("all"))
        if body.winfo_reqheight() > viewport.winfo_height() + 2:
            scrollbar.pack(side="right", fill="y")
        else:
            scrollbar.pack_forget()

    body.bind("<Configure>", resize)
    viewport.bind("<Configure>", resize)
    window.bind("<MouseWheel>", lambda event: viewport.yview_scroll(-int(event.delta / 120), "units"))
    footer = tk.Label(main, text="Changes save automatically", bg=BG, fg=MUTED,
                      font=(FONT, 8), anchor="w")
    footer.grid(row=3, column=0, sticky="ew", pady=(10, 0))
    buttons, cards, images = {}, [], []

    def saved():
        on_change()
        footer.configure(text="Saved")
        window.after(1800, lambda: footer.configure(text="Changes save automatically")
                     if footer.winfo_exists() else None)

    def api_request(method, payload=None):
        port = int(os.environ.get("SCREEN_ASSISTANT_PORT", "8000"))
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
            except RuntimeError:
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
        images.clear()
        viewport.yview_moveto(0)
        for name, button in buttons.items():
            button.configure(bg=TINT if name == tab else SIDEBAR, fg=FG if name == tab else MUTED)
        intro = tk.Frame(body, bg=BG)
        intro.pack(fill="x")
        content = tk.Frame(body, bg=BG)
        content.pack(fill="x", pady=(12, 0))
        column_state = {"count": None, "cards": 0}
        def layout_page_cards(event=None):
            if tab != "Pages" or not content.winfo_exists():
                return
            available = max(1, content.winfo_width())
            columns = max(1, min(4, (available + 8) // 216))
            card_count = len(cards)
            if columns == column_state["count"] and card_count == column_state["cards"]:
                return
            if columns != column_state["count"]:
                for column in range(4):
                    content.grid_columnconfigure(
                        column, weight=1 if column < columns else 0,
                        uniform="pet-pages" if column < columns else "",
                        minsize=0)
            column_state["count"] = columns
            column_state["cards"] = card_count
            card_width = min(440, max(208, (available - 8 * (columns - 1)) // columns))
            content.grid_anchor("center")
            for index, card in enumerate(cards):
                column = index % columns
                card.configure(width=card_width)
                card.grid(row=index // columns, column=column, sticky="ew",
                          padx=(0, 8) if column < columns-1 else (0, 0), pady=(0, 8))
        content.bind("<Configure>", layout_page_cards)
        tk.Label(intro, text=tab, bg=BG, fg=FG, font=(FONT, 15, "bold")).pack(anchor="w")
        tk.Label(intro, text=("Personalize your desktop companion." if tab == "General"
                              else "Choose the companion shown on your desktop."),
                 bg=BG, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(2, 0))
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
                card = SettingCard(content, title, description, key, values[key], change)
                controls[key] = card
                card.pack(fill="x", pady=(0, 8))
            try:
                api_state = api_request("GET")
                api_description = ("Saved key " + api_state["masked"] if api_state["configured"]
                                   else "Add a Gemini API key to connect.")
                configured = api_state["configured"]
            except RuntimeError:
                api_description, configured = "Manage the key used for Gemini Live.", False
            card = SettingCard(content, "Gemini API", api_description, "api", configured, edit_api)
            card.pack(fill="x", pady=(0, 8))
        else:
            pets = available_pets()
            page_items = pages()
            if not page_items:
                tk.Label(content,
                         text="No companion artwork was found. Rebuild ORBits or add a pet folder with main.gif, main.png, or processed/main.webp.",
                         bg=CARD, fg=MUTED, font=(FONT, 9), wraplength=440,
                         justify="left", padx=14, pady=14).pack(fill="x")
            for page in page_items:
                name = page["id"]
                photo = None
                brand_logo = None
                try:
                    with Image.open(artwork(pets[name], "main")) as source:
                        image = source.convert("RGBA")
                    box = image.getchannel("A").getbbox()
                    if box:
                        image = image.crop(box)
                    image.thumbnail((98, 98), Image.Resampling.LANCZOS)
                    photo = ImageTk.PhotoImage(image, master=window)
                    images.append(photo)
                except Exception:
                    logging.exception("Could not load preview artwork for pet %s", name)
                if page.get("logo"):
                    try:
                        with Image.open(page["logo"]) as source:
                            brand_logo = ImageTk.PhotoImage(source.convert("RGBA"), master=window)
                            images.append(brand_logo)
                    except Exception:
                        logging.exception("Could not load brand mark for pet %s", name)

                def choose(n=name):
                    select_pet(n)
                    for item in cards:
                        item.set_active(item is card_by_name[n])
                    saved()

                detail = page.get("agent") or ("Active companion" if name == selected_pet()
                                                 else "Desktop companion")
                card = SettingCard(content, page["label"], detail, "page",
                                   name == selected_pet(), choose, photo, brand_logo)
                cards.append(card)
                card_by_name[name] = card
                layout_page_cards()
            layout_page_cards()

    controls, card_by_name = {}, {}
    for name in ("General", "Pages"):
        button = tk.Button(nav, text=name, anchor="w", command=lambda n=name: show(n), bd=0,
                           relief="flat", activebackground=HOVER, activeforeground=FG,
                           font=(FONT, 10, "bold"), padx=12, pady=8, cursor="hand2")
        button.pack(fill="x", pady=2)
        buttons[name] = button

    drag = {"offset": None}
    def start_drag(event):
        drag["offset"] = (event.x_root - window.winfo_x(), event.y_root - window.winfo_y())
    def move_drag(event):
        if drag["offset"]:
            x = max(0, min(window.winfo_screenwidth()-window.winfo_width(), event.x_root-drag["offset"][0]))
            y = max(0, min(window.winfo_screenheight()-window.winfo_height(), event.y_root-drag["offset"][1]))
            window.geometry(f"+{x}+{y}")
    for widget in (header, labels):
        widget.bind("<ButtonPress-1>", start_drag)
        widget.bind("<B1-Motion>", move_drag)

    grip = tk.Canvas(window, width=18, height=18, bg=BG, highlightthickness=0,
                     cursor="size_nw_se")
    grip.place(relx=1, rely=1, anchor="se", x=-5, y=-5)
    for offset in (0, 5, 10):
        grip.create_line(17-offset, 17, 17, 17-offset, fill="#667391", width=1)
    resize_state = {"start": None, "geometry": None, "job": None}
    def start_resize(event):
        resize_state["start"] = (event.x_root, event.y_root,
                                  window.winfo_width(), window.winfo_height(),
                                  window.winfo_x(), window.winfo_y())
    def move_resize(event):
        start = resize_state["start"]
        if not start:
            return
        px, py, start_width, start_height, x, y = start
        max_width = max(650, window.winfo_screenwidth() - max(0, x))
        max_height = max(410, window.winfo_screenheight() - max(0, y))
        width = max(650, min(max_width, start_width + event.x_root - px))
        height = max(410, min(max_height, start_height + event.y_root - py))
        resize_state["geometry"] = (width, height, x, y)
        if resize_state["job"] is None:
            resize_state["job"] = window.after(16, apply_resize)
    def apply_resize():
        resize_state["job"] = None
        geometry = resize_state["geometry"]
        if geometry and window.winfo_exists():
            window.geometry(f"{geometry[0]}x{geometry[1]}+{geometry[2]}+{geometry[3]}")
    def stop_resize(event=None):
        if resize_state["job"] is not None:
            window.after_cancel(resize_state["job"])
            resize_state["job"] = None
            apply_resize()
        resize_state["start"] = None
    grip.bind("<ButtonPress-1>", start_resize)
    grip.bind("<B1-Motion>", move_resize)
    grip.bind("<ButtonRelease-1>", stop_resize)
    window.bind("<Escape>", lambda event: window.destroy())
    show("General")
    window.update_idletasks()
    x = max(0, (window.winfo_screenwidth()-window.winfo_reqwidth())//2)
    y = max(0, (window.winfo_screenheight()-window.winfo_reqheight())//2)
    window.geometry(f"+{x}+{y}")
    window.lift()
    return window
