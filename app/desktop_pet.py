"""Always-on-top native desktop companion."""
import queue
import math
import os
import time
import tkinter as tk
from tkinter import filedialog, font as tkfont

from PIL import Image, ImageTk

from .pet_art import pet_frame
from .pet_assets import PetArtwork, desktop_sprite
from .pet_client import PetClient
from .pet_menu import PetMenu, WIDTH
from .pet_preferences import preferences, save_preferences
from .pet_settings_window import open_settings

KEY = "#ff00ff"
BG = "#202438"
FG = "#eef3ff"
BLUE = "#80a3ff"
PAD = 22
PET_BOTTOM = 110 + PAD
HEIGHT = 158 + PAD


def rounded_surface(canvas, x, y, right, bottom, radius, fill, border, tag):
    """Draw straight edges joined by quarter-circle corners."""
    r = min(radius, (right - x) / 2, (bottom - y) / 2)
    options = {"fill": fill, "outline": "", "tags": tag}
    canvas.create_rectangle(x + r, y, right - r, bottom, **options)
    canvas.create_rectangle(x, y + r, right, bottom - r, **options)
    corners = (
        (x, y, 90),
        (right - 2*r, y, 0),
        (right - 2*r, bottom - 2*r, 270),
        (x, bottom - 2*r, 180),
    )
    for left, top, angle in corners:
        canvas.create_oval(left, top, left + 2*r, top + 2*r, **options)
    for left, top, angle in corners:
        canvas.create_arc(left, top, left + 2*r, top + 2*r, start=angle,
                          extent=90, style="arc", outline=border, width=1, tags=tag)
    for points in (
        (x+r, y, right-r, y), (right, y+r, right, bottom-r),
        (x+r, bottom, right-r, bottom), (x, y+r, x, bottom-r),
    ):
        canvas.create_line(*points, fill=border, width=1, tags=tag)
    canvas.tag_lower(tag)


class DesktopPet:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("ORBits Pet")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-transparentcolor", KEY)
            background = KEY
        except tk.TclError:
            background = BG
        self.root.configure(bg=background)
        self.canvas = tk.Canvas(self.root, width=146, height=HEIGHT, bg=background, highlightthickness=0)
        self.canvas.pack()
        self.frames = {state: [ImageTk.PhotoImage(desktop_sprite(pet_frame(i, state)), master=self.root) for i in range(4)]
                       for state in ("idle", "listening", "speaking", "research", "looking", "jump")}
        self.artwork = PetArtwork(self.root)
        self.client = PetClient()
        prefs = preferences()
        self.voice = False
        self.working = False
        self.headphones = tk.BooleanVar(value=prefs["headphones"])
        self.client.headphones = prefs["headphones"]
        self.settings_window = None
        self.next_preferences_check = 0
        self.popup = None
        self.compose = None
        self.compose_entry = None
        self.compose_bar = None
        self.compose_height = 42
        self.caption = None
        self.caption_label = None
        self.caption_canvas = None
        self.caption_expanded = False
        self.caption_reply = None
        self.caption_height = 58
        self.caption_text = "Listening…"
        self.caption_role = None
        self.caption_until = 0
        self.caption_font = tkfont.Font(root=self.root, family="Segoe UI", size=11)
        self.show_captions = tk.BooleanVar(value=prefs["captions"])
        self.log = None
        self.entry = None
        self.drag_start = None
        self.moved = False
        self.frame = 0
        self.last_draw = None
        self.last_kind = None
        self.history = []
        self.restore_position = None
        self.menu = None
        self.menu_position = None
        self.jump_started = None
        self.jump_duration = .5
        self.jump_has_art = False
        self.hover_armed = True
        self.hover_ready = False
        self.pointer_inside = False
        self.outside_since = None
        self.last_pointer = self.root.winfo_pointerxy()
        self.last_root = None
        self.looking = False
        self.root.update_idletasks()
        self.root.geometry(f"+{max(0, self.root.winfo_screenwidth()-176)}+{max(0, self.root.winfo_screenheight()-257)}")
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Button-3>", self.context_menu)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(250, self.initialize_hover)
        self.tick()

    def virtual_screen_bounds(self):
        """Return the bounding rectangle for all attached displays."""
        if os.name == "nt":
            try:
                import ctypes
                user32 = ctypes.windll.user32
                left = user32.GetSystemMetrics(76)   # SM_XVIRTUALSCREEN
                top = user32.GetSystemMetrics(77)    # SM_YVIRTUALSCREEN
                width = user32.GetSystemMetrics(78)  # SM_CXVIRTUALSCREEN
                height = user32.GetSystemMetrics(79) # SM_CYVIRTUALSCREEN
                if width > 0 and height > 0:
                    return left, top, left + width, top + height
            except (AttributeError, OSError):
                pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def move_to_screen_position(self, x, y):
        """Move the native pet window to absolute virtual-desktop coordinates."""
        if os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes
                user32 = ctypes.WinDLL("user32", use_last_error=True)
                hwnd_type = wintypes.HWND
                get_ancestor = user32.GetAncestor
                get_ancestor.argtypes = (hwnd_type, wintypes.UINT)
                get_ancestor.restype = hwnd_type
                set_window_pos = user32.SetWindowPos
                set_window_pos.argtypes = (
                    hwnd_type, hwnd_type, ctypes.c_int, ctypes.c_int,
                    ctypes.c_int, ctypes.c_int, wintypes.UINT,
                )
                set_window_pos.restype = wintypes.BOOL

                # winfo_id can identify a Tk child HWND. Move the top-level native
                # window and declare pointer-sized handles explicitly for 64-bit
                # Windows. This keeps the pet canvas and its mouse bindings intact.
                hwnd = get_ancestor(hwnd_type(self.root.winfo_id()), 2)  # GA_ROOT
                flags = 0x0001 | 0x0004 | 0x0010  # NOSIZE | NOZORDER | NOACTIVATE
                if hwnd and set_window_pos(
                    hwnd, hwnd_type(0), int(x), int(y), 0, 0, flags
                ):
                    return
            except Exception:
                pass
        self.root.geometry(f"+{int(x)}+{int(y)}")

    def activity(self):
        if self.working:
            return "research"
        if self.voice and self.client.playback.active:
            return "speaking"
        if self.compose or self.looking:
            return "looking"
        return "listening" if self.voice else "idle"

    def draw(self, activity):
        c = self.canvas
        c.delete("all")
        bob = 0 if activity == "idle" else round(math.sin(self.frame / 21) * 2)
        jumping = self.jump_active()
        jump = self.jump_offset() if jumping and not self.jump_has_art else 0
        if activity == "speaking":
            phase = self.client.playback.mouth_phase
        elif activity == "research":
            phase = (self.frame // 5) % 4
        else:
            phase = 3 if activity == "idle" and self.frame % 300 in (295, 296, 297) else 0
        sprite_state = activity
        if jumping:
            sprite_state = "jump"
            phase = int((16-jump) / 4) % 4
        now_ms = int(time.monotonic() * 1000)
        if jumping and self.jump_has_art:
            custom = self.artwork.frame("jump", now_ms, started_ms=int(self.jump_started * 1000), loop=False)
        else:
            custom = None if jumping else self.artwork.frame(activity, now_ms)
        fallback = self.frames.get(sprite_state, self.frames["idle"])[phase]
        c.create_image(73, 57+bob-jump, image=custom or fallback)
        rounded_surface(c, 13, 113, 133, 153, 20, "#191a1c", "#252629", "toolbar")
        # Text button, drawn with lines for consistent rendering on Windows.
        c.create_line(35, 138, 32, 138, 32, 126, 43, 126, fill=FG, width=2)
        c.create_line(36, 135, 46, 125, 49, 128, 39, 138, 35, 139, fill=FG, width=2, joinstyle="round")
        c.create_line(54, 123, 54, 143, fill="#343538")
        for i, height in enumerate((5, 11, 17, 11, 5)):
            if activity in ("speaking", "listening"):
                height += (self.frame + i*2) % 5
            x = 65 + i*4
            c.create_line(x, 133-height/2, x, 133+height/2, fill=BLUE if self.voice else FG, width=2, capstyle="round")
        c.create_line(91, 123, 91, 143, fill="#343538")
        c.create_line(108, 130, 113, 135, 118, 130, fill=FG, width=2, joinstyle="round")
        if self.voice:
            c.create_oval(111, 20, 120, 29, fill="#77e6be", outline="#254d46")
        if self.client.screen.is_set():
            c.create_oval(26, 20, 35, 29, fill="#ffb85c", outline="#6a4320")
        c.move("all", 0, PAD)

    def tick(self):
        self.frame += 1
        now_ms = int(time.monotonic() * 1000)
        if self.artwork.refresh_selection(now_ms):
            self.jump_started = None
            self.last_draw = None
        if now_ms >= self.next_preferences_check:
            self.sync_preferences()
            self.next_preferences_check = now_ms + 1000
        self.track_pointer()
        if self.voice or self.working or self.compose or self.popup or self.drag_start:
            self.jump_started = None
        activity = self.activity()
        appearance = (round(math.sin(self.frame / 21) * (1 if activity == "idle" else 2)),
                      self.jump_active(), self.jump_offset(), self.frame % 300 in (295, 296, 297), activity, self.client.screen.is_set(),
                      self.client.playback.mouth_phase if activity == "speaking"
                      else (self.frame // 5) % 4 if activity == "research" else 0,
                      (self.frame // 2) % 5 if activity == "listening" else 0,
                      int(time.monotonic() * 10) if self.artwork.folder else 0)
        if appearance != self.last_draw:
            self.draw(activity)
            self.last_draw = appearance
        while True:
            try:
                event = self.client.events.get_nowait()
            except queue.Empty:
                break
            kind = event.get("type")
            if getattr(self, "tasks", None) and self.tasks.winfo_exists():
                self.tasks.voice_event(kind, event.get("text", ""))
            if kind in ("transcript", "user_transcript"):
                self.append("Assistant" if kind == "transcript" else "You", event.get("text", ""), stream=True)
                role = "Pet" if kind == "transcript" else "You"
                if self.caption_role == role:
                    self.caption_text += event.get("text", "")
                else:
                    self.caption_role = role
                    self.caption_text = role + ": " + event.get("text", "")
                self.caption_text = self.caption_text[-500:]
                if not self.voice:
                    self.caption_until = time.monotonic() + 20
                self.update_caption()
                if self.caption_label:
                    self.caption_label.configure(text=self.caption_line())
                if self.caption_canvas:
                    self.caption_canvas.itemconfigure("title", text=self.caption_role or "Pet")
                self.refresh_caption_reply()
            elif kind == "turn_complete":
                self.last_kind = None
                if not self.voice:
                    self.caption_until = time.monotonic() + 10
            elif kind == "tool_pending":
                self.working = event.get("mode") in ("research", "site")
            elif kind == "tool_result":
                self.working = False
                self.append("Assistant", event.get("text", ""))
                self.publish_caption(event.get("text", ""))
            elif kind in ("tool_error", "tool_cancelled"):
                self.working = False
                if kind == "tool_error":
                    self.append("Status", event.get("text", "Tool failed."))
                    self.publish_caption(event.get("text", "Tool failed."))
            elif kind in ("pet_error", "pet_screen_error", "error"):
                self.working = False
                self.voice = False
                self.client.set_voice(False)
                self.update_caption()
                self.show_popup()
                self.append("Status", event.get("text", "Connection failed."))
            elif kind == "pet_disconnected":
                self.voice = False
                self.working = False
                self.update_caption()
        if self.caption and not self.voice and not self.caption_expanded and time.monotonic() >= self.caption_until:
            self.update_caption()
            self.close_if_unused()
        if self.caption_canvas:
            color = ("#75dfaf", "#4cb88d", "#75dfaf", "#a5efd0")[(self.frame // 5) % 4]
            self.caption_canvas.itemconfigure("status", fill=color)
        self.root.after(33, self.tick)

    def jump_active(self, now=None):
        if self.jump_started is None:
            return False
        now = time.monotonic() if now is None else now
        if now - self.jump_started >= self.jump_duration:
            self.jump_started = None
            return False
        return True

    def jump_offset(self):
        if not self.jump_active() or self.jump_has_art:
            return 0
        t = (time.monotonic() - self.jump_started) / self.jump_duration
        return round(8 * 4 * t * (1-t))

    def initialize_hover(self):
        self.last_pointer = self.root.winfo_pointerxy()
        self.last_root = (self.root.winfo_rootx(), self.root.winfo_rooty())
        x = self.last_pointer[0] - self.last_root[0]
        y = self.last_pointer[1] - self.last_root[1]
        self.pointer_inside = 15 <= x <= 131 and PAD <= y < PET_BOTTOM
        self.hover_armed = not self.pointer_inside
        self.hover_ready = True

    def track_pointer(self, pointer=None, position=None, now=None):
        pointer = pointer or self.root.winfo_pointerxy()
        position = position or (self.root.winfo_rootx(), self.root.winfo_rooty())
        now = time.monotonic() if now is None else now
        x, y = pointer[0]-position[0], pointer[1]-position[1]
        inside = 15 <= x <= 131 and PAD <= y < PET_BOTTOM
        self.looking = 13 <= x < 54 and PET_BOTTOM <= y < HEIGHT
        if position != self.last_root or not self.hover_ready:
            self.jump_started = None
            self.last_root, self.last_pointer, self.pointer_inside = position, pointer, inside
            self.hover_armed = not inside
            self.outside_since = None
            return
        if not inside:
            self.outside_since = self.outside_since if self.outside_since is not None else now
            if now - self.outside_since >= .18:
                self.hover_armed = True
        else:
            if (not self.pointer_inside and pointer != self.last_pointer and self.hover_armed
                    and not self.voice and not self.working
                    and not self.menu and not self.compose and not self.popup and not self.drag_start):
                self.hover_armed = False
                if not self.jump_active(now):
                    duration = self.artwork.duration("jump")
                    self.jump_has_art = duration > 0
                    self.jump_duration = duration / 1000 if duration else .5
                    self.jump_started = now
            self.outside_since = None
        self.pointer_inside, self.last_pointer = inside, pointer

    def press(self, event):
        self.drag_start = (event.x_root, event.y_root, self.root.winfo_x(), self.root.winfo_y(), event.y)
        self.moved = False

    def drag(self, event):
        if not self.drag_start or self.drag_start[4] >= PET_BOTTOM:
            return
        sx, sy, wx, wy, _ = self.drag_start
        if abs(event.x_root-sx) + abs(event.y_root-sy) > 5:
            self.moved = True
            self.restore_position = None
            left, top, right, bottom = self.virtual_screen_bounds()
            x = max(left, min(right-146, wx+event.x_root-sx))
            y = max(top, min(bottom-HEIGHT, wy+event.y_root-sy))
            self.move_to_screen_position(x, y)
            if self.popup:
                self.position_popup()
            self.position_compose()
            self.position_caption()

    def release(self, event):
        if self.drag_start and not self.moved:
            if self.drag_start[4] >= PET_BOTTOM:
                if event.x < 54:
                    self.toggle_compose()
                elif event.x < 91:
                    self.toggle_voice()
                else:
                    self.dropdown()
            else:
                self.toggle_voice()
        self.drag_start = None

    def toggle_voice(self):
        if self.voice and self.client.playback.active:
            self.client.interrupt()
            return
        self.set_voice(not self.voice)

    def set_voice(self, enabled):
        self.voice = enabled
        if enabled:
            self.caption_role = None
            self.caption_text = "Listening…"
        self.client.set_voice(self.voice)
        self.update_caption()
        if not self.voice and not self.popup and not self.compose and not self.client.screen.is_set():
            self.client.close()
        self.last_draw = None

    def position_caption(self):
        if not self.caption:
            return
        x = max(0, min(self.root.winfo_x() - 92, self.root.winfo_screenwidth() - 330))
        y = max(0, self.root.winfo_y() - self.caption_height - 8)
        self.caption.geometry(f"330x{self.caption_height}+{x}+{y}")

    def caption_line(self):
        text = " ".join(self.caption_body().split())
        if self.caption_font.measure(text) <= 246:
            return text
        while text and self.caption_font.measure(text + "…") > 246:
            text = text[:-1]
        return text.rstrip() + "…"

    def caption_body(self):
        prefix = (self.caption_role + ": ") if self.caption_role else ""
        return self.caption_text.removeprefix(prefix) if prefix else self.caption_text

    def dismiss_caption(self):
        self.caption_until = 0
        if self.caption:
            self.caption.destroy()
        self.caption = self.caption_label = self.caption_canvas = self.caption_reply = None
        self.caption_expanded = False
        self.caption_height = 58
        if self.restore_position and not self.voice and not self.compose and not self.popup:
            x, y = self.restore_position
            self.root.geometry(f"+{x}+{y}")
            self.restore_position = None

    def publish_caption(self, text):
        self.caption_role = None
        self.caption_text = text
        self.caption_until = time.monotonic() + 20
        self.update_caption()
        if self.caption_label:
            self.caption_label.configure(text=self.caption_line())
        if self.caption_canvas:
            self.caption_canvas.itemconfigure("title", text="Pet")
        self.refresh_caption_reply()

    def refresh_caption_reply(self):
        if not self.caption_reply:
            return
        self.caption_reply.configure(state="normal")
        self.caption_reply.delete("1.0", "end")
        self.caption_reply.insert("1.0", self.caption_body())
        self.caption_reply.configure(state="disabled")
        self.caption_reply.see("end")

    def toggle_caption_expanded(self):
        if not self.caption:
            return
        self.caption_expanded = not self.caption_expanded
        self.caption_height = 232 if self.caption_expanded else 58
        if self.caption_expanded and self.root.winfo_y() < self.caption_height + 8:
            self.restore_position = self.restore_position or (self.root.winfo_x(), self.root.winfo_y())
            self.root.geometry(f"+{self.root.winfo_x()}+{self.caption_height + 8}")
            self.root.update_idletasks()
        canvas = self.caption_canvas
        canvas.itemconfigure("reply", state="normal" if self.caption_expanded else "hidden")
        canvas.itemconfigure("arrow", text="⌃" if self.caption_expanded else "↵")
        self.paint_caption()
        self.position_caption()
        self.refresh_caption_reply()

    def paint_caption(self):
        if not self.caption_canvas:
            return
        c = self.caption_canvas
        c.delete("surface")
        h = self.caption_height
        radius = 28 if self.caption_expanded else (h-2)/2
        rounded_surface(c, 1, 1, 329, h-1, radius, "#252629", "#55565a", "surface")

    def animate_caption_in(self, window, step=0):
        if self.caption is not window:
            return
        try:
            window.attributes("-alpha", min(1.0, 0.45 + step * 0.11))
        except tk.TclError:
            return
        if step < 5:
            self.root.after(25, lambda: self.animate_caption_in(window, step + 1))

    def update_caption(self):
        if (not self.voice and not self.caption_expanded and time.monotonic() >= self.caption_until) or not self.show_captions.get() or self.popup:
            self.dismiss_caption()
            return
        if self.caption:
            self.position_caption()
            return
        self.root.update_idletasks()
        x, y = self.root.winfo_x(), self.root.winfo_y()
        if y < self.caption_height + 8:
            self.restore_position = self.restore_position or (x, y)
            self.root.geometry(f"+{x}+{self.caption_height + 8}")
            self.root.update_idletasks()
        win = self.caption = tk.Toplevel(self.root, bg=KEY)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        try:
            win.attributes("-transparentcolor", KEY)
        except tk.TclError:
            win.configure(bg="#252629")
        c = self.caption_canvas = tk.Canvas(win, bg=KEY, highlightthickness=0)
        c.pack(fill="both", expand=True)
        self.paint_caption()
        c.create_oval(17, 14, 31, 28, fill="#75dfaf", outline="", tags="status")
        c.create_text(24, 21, text="✓", fill="#183b2c", font=("Segoe UI", 8, "bold"))
        c.create_text(39, 17, text="Pet", anchor="w", fill=FG, font=("Segoe UI", 10, "bold"), tags="title")
        self.caption_label = tk.Label(c, text=self.caption_line(), bg="#252629", fg="#bec0c7",
                                      font=self.caption_font, anchor="w", padx=0, pady=0)
        c.create_window(39, 37, window=self.caption_label, width=244, height=22, anchor="w")
        c.create_oval(292, 13, 320, 41, fill="#3b3d41", outline="", tags="expand")
        c.create_text(306, 27, text="↵", fill=FG, font=("Segoe UI", 12), tags=("expand", "arrow"))
        c.tag_bind("expand", "<Button-1>", lambda event: self.toggle_caption_expanded())
        c.create_oval(2, 1, 18, 17, fill="#34353a", outline="#55565a", tags="dismiss")
        c.create_text(10, 9, text="×", fill=FG, font=("Segoe UI", 9), tags="dismiss")
        c.tag_bind("dismiss", "<Button-1>", lambda event: self.dismiss_caption())
        self.caption_reply = tk.Text(c, bg="#252629", fg=FG, font=self.caption_font, wrap="word",
                                     borderwidth=0, highlightthickness=0, state="disabled")
        c.create_window(19, 54, window=self.caption_reply, width=292, height=160,
                        anchor="nw", state="hidden", tags="reply")
        self.position_caption()
        self.animate_caption_in(win)

    def position_popup(self):
        if not self.popup:
            return
        x, y = self.root.winfo_x(), self.root.winfo_y() + 151 + PAD
        x = max(0, min(x-90, self.root.winfo_screenwidth()-360))
        if y + 320 > self.root.winfo_screenheight():
            y = max(0, self.root.winfo_y()-322)
        self.popup.geometry(f"360x310+{x}+{y}")

    def position_compose(self):
        if self.compose:
            x = max(0, min(self.root.winfo_x()-92, self.root.winfo_screenwidth()-330))
            y = self.root.winfo_y()+151+PAD
            self.compose.geometry(f"330x{self.compose_height}+{x}+{y}")

    def toggle_compose(self):
        if self.compose:
            self.hide_compose()
        else:
            self.show_compose()

    def paint_compose(self):
        if not self.compose_bar:
            return
        bar = self.compose_bar
        bar.delete("surface")
        h = self.compose_height
        rounded_surface(bar, 1, 1, 329, h-1, (h-2)/2,
                        "#23252c", "#414652", "surface")

    def show_compose(self):
        if self.compose:
            self.compose_entry.focus_force()
            return
        if self.popup:
            self.hide_popup()
        self.root.update_idletasks()
        x, y = self.root.winfo_x(), self.root.winfo_y()
        if y + 151 + PAD + 94 > self.root.winfo_screenheight():
            self.restore_position = self.restore_position or (x, y)
            self.root.geometry(f"+{x}+{max(0, self.root.winfo_screenheight()-151-PAD-102)}")
            self.root.update_idletasks()
        win = self.compose = tk.Toplevel(self.root, bg=KEY)
        self.compose_height = 42
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        try:
            win.attributes("-transparentcolor", KEY)
        except tk.TclError:
            win.configure(bg=BG)
        self.position_compose()
        bar = self.compose_bar = tk.Canvas(win, width=330, height=42, bg=KEY, highlightthickness=0)
        bar.pack(fill="both", expand=True)
        self.paint_compose()
        bar.create_oval(10, 9, 34, 33, fill="#333640", outline="", tags="plus")
        bar.create_line(17, 21, 27, 21, fill=FG, width=2, tags="plus")
        bar.create_line(22, 16, 22, 26, fill=FG, width=2, tags="plus")
        bar.create_oval(296, 9, 320, 33, fill="#385681", outline="", tags="send")
        bar.create_line(308, 26, 308, 15, 303, 20, 308, 15, 313, 20,
                        fill=FG, width=2, capstyle="round", joinstyle="round", tags="send")
        self.compose_entry = tk.Entry(win, bg="#23252c", fg=FG, insertbackground=FG,
                                      relief="flat", borderwidth=0, font=("Segoe UI", 11))
        bar.create_window(162, 21, window=self.compose_entry, width=246, height=26)
        self.compose_hint = tk.Label(win, text="Ask the pet…" if self.history else "Start new chat",
            bg="#23252c", fg="#9da4b5", anchor="w", font=("Segoe UI", 10))
        self.compose_hint.place(x=42, y=8, width=240, height=26)
        def update_hint(event=None):
            if self.compose_entry and self.compose_entry.get():
                self.compose_hint.place_forget()
            else:
                self.compose_hint.place(x=42, y=8, width=240, height=26)
        self.compose_entry.bind("<KeyRelease>", update_hint)
        self.compose_entry.bind("<Return>", lambda event: self.submit_compose())
        self.compose_entry.bind("<Escape>", lambda event: self.hide_compose())
        bar.tag_bind("plus", "<Button-1>", lambda event: self.dropdown())
        bar.tag_bind("send", "<Button-1>", lambda event: self.submit_compose())
        self.compose_hint.bind("<Button-1>", lambda event: self.compose_entry.focus_force())
        self.compose_entry.focus_force()
        self.update_caption()
        self.position_caption()

    def submit_compose(self):
        if not self.compose_entry:
            return
        text = self.compose_entry.get().strip()
        if not text:
            return
        self.compose_entry.delete(0, "end")
        self.compose_hint.place(x=42, y=8, width=240, height=26)
        self.append("You", text)
        self.caption_role = None
        self.caption_text = "Pet: Thinking…"
        self.caption_until = time.monotonic() + 60
        self.publish_caption("Thinking…")
        try:
            self.client.send(text)
        except queue.Full:
            self.append("Status", "Message queue is full. Try again.")

    def hide_compose(self, keep_session=False):
        if self.compose:
            self.compose.destroy()
        self.compose = self.compose_entry = None
        self.compose_bar = None
        if self.restore_position and not self.voice:
            x, y = self.restore_position
            self.root.geometry(f"+{x}+{y}")
            self.restore_position = None
        self.position_caption()
        self.update_caption()
        if not keep_session:
            self.close_if_unused()

    def show_popup(self):
        if self.popup:
            self.popup.lift()
            self.entry.focus_set()
            return
        if self.compose:
            self.hide_compose(keep_session=True)
        if self.caption:
            self.dismiss_caption()
        self.root.update_idletasks()
        x, y = self.root.winfo_x(), self.root.winfo_y()
        if y + 151 + PAD + 320 > self.root.winfo_screenheight():
            self.restore_position = self.restore_position or (x, y)
            self.root.geometry(f"+{x}+{max(0, self.root.winfo_screenheight()-480-PAD)}")
            self.root.update_idletasks()
        p = self.popup = tk.Toplevel(self.root, bg=BG)
        p.overrideredirect(True)
        p.attributes("-topmost", True)
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(1, weight=1)
        self.position_popup()
        header = tk.Frame(p, bg=BG)
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(9, 5))
        tk.Label(header, text="Pet chat", bg=BG, fg=FG, font=("Segoe UI", 11, "bold")).pack(side="left")
        tk.Button(header, text="×", command=self.hide_popup, bg=BG, fg=FG, relief="flat").pack(side="right")
        self.log = tk.Text(p, height=1, width=1, bg="#181d30", fg=FG, relief="flat", wrap="word", font=("Segoe UI", 10),
                           state="disabled", padx=8, pady=6)
        self.log.grid(row=1, column=0, sticky="nsew", padx=12, pady=4)
        self.render_history()
        row = tk.Frame(p, bg=BG)
        row.grid(row=2, column=0, sticky="ew", padx=12, pady=(4, 10))
        self.entry = tk.Entry(row, bg="#303852", fg=FG, insertbackground=FG, relief="flat", font=("Segoe UI", 10))
        self.entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.entry.insert(0, "Type a message…")
        self.entry.configure(fg="#a6b0c8")
        self.entry.placeholder = True
        def clear_placeholder(event):
            if self.entry and self.entry.placeholder:
                self.entry.delete(0, "end")
                self.entry.configure(fg=FG)
                self.entry.placeholder = False
        def restore_placeholder(event):
            if self.entry and not self.entry.get():
                self.entry.insert(0, "Type a message…")
                self.entry.configure(fg="#a6b0c8")
                self.entry.placeholder = True
        self.entry.bind("<FocusIn>", clear_placeholder)
        self.entry.bind("<FocusOut>", restore_placeholder)
        self.entry.bind("<Return>", lambda event: self.submit())
        self.entry.bind("<Escape>", lambda event: self.hide_popup())
        tk.Button(row, text="Send", command=self.submit, bg="#5279e8", fg="white", relief="flat").pack(side="right", padx=(6, 0))
        self.entry.focus_force()

    def append(self, label, text, stream=False):
        if stream and self.last_kind == label and self.history:
            self.history[-1][1] += text
        else:
            self.history.append([label, text])
            self.history = self.history[-100:]
        self.last_kind = label if stream else None
        self.render_history()

    def render_history(self):
        if not self.log:
            return
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.insert("end", "\n".join(label + ": " + text for label, text in self.history))
        self.log.see("end")
        self.log.configure(state="disabled")

    def submit(self):
        if getattr(self.entry, "placeholder", False):
            self.entry.focus_set()
            return
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, "end")
        self.append("You", text)
        try:
            self.client.send(text)
        except queue.Full:
            self.append("Status", "Message queue is full. Try again.")

    def hide_popup(self):
        if self.popup:
            self.popup.destroy()
        self.popup = self.log = self.entry = None
        self.last_kind = None
        if self.restore_position and not self.voice:
            x, y = self.restore_position
            self.root.geometry(f"+{x}+{y}")
            self.restore_position = None
        self.update_caption()
        if not self.voice and not self.client.screen.is_set():
            self.client.close()

    def sync_preferences(self):
        values = preferences()
        if self.show_captions.get() != values["captions"]:
            self.show_captions.set(values["captions"])
            self.update_caption()
        self.headphones.set(values["headphones"])
        self.client.headphones = values["headphones"]

    def show_settings(self):
        if self.settings_window and self.settings_window.winfo_exists():
            self.settings_window.lift()
            self.settings_window.focus_force()
            return
        self.settings_window = open_settings(self.root, self.settings_changed)

    def settings_changed(self):
        self.sync_preferences()
        if self.artwork.refresh_selection(int(time.monotonic() * 1000), force=True):
            self.jump_started = None
            self.last_draw = None

    def show_tasks(self):
        from .task_window import TaskWindow
        if not getattr(self, "tasks", None) or not self.tasks.winfo_exists():
            self.tasks = TaskWindow(self.root, self)
        self.tasks.lift()

    def menu_items(self):
        def captions():
            save_preferences(captions=not self.show_captions.get())
            self.sync_preferences()
        def headphones():
            save_preferences(headphones=not self.headphones.get())
            self.sync_preferences()
        return [
            ("text", "Text chat", self.show_compose, None),
            ("text", "Chat history", self.show_popup, None),
            ("screen", "Desktop tasks", self.show_tasks, None),
            ("voice", "Stop voice" if self.voice else "Start voice", lambda: self.set_voice(not self.voice), None),
            ("shot", "Take screenshot", lambda: self.choose_monitor(screenshot=True), None),
            ("screen", "Stop screen sharing" if self.client.screen.is_set() else "Share screen", self.toggle_screen, None),
            None,
            ("captions", "Live captions", captions, self.show_captions.get()),
            ("headphones", "Headphone mode", headphones, self.headphones.get()),
            None,
            ("settings", "Settings", self.show_settings, None),
            None,
            ("close", "Close pet", self.close, None),
        ]

    def dropdown(self):
        if self.menu:
            self.menu.close()
            return
        self.menu = PetMenu(self.root, self.menu_items(), self.menu_closed)
        self.root.update_idletasks()
        x, y = self.root.winfo_x(), self.root.winfo_y()
        anchor = HEIGHT + (50 if self.compose else 0)
        if y + anchor + self.menu.height > self.root.winfo_screenheight():
            self.menu_position = (x, y)
            self.root.geometry(f"+{x}+{max(0, self.root.winfo_screenheight()-anchor-self.menu.height-8)}")
            self.root.update_idletasks()
            self.position_compose()
        if self.caption:
            self.caption.withdraw()
        x = max(0, min(self.root.winfo_x()+16, self.root.winfo_screenwidth()-WIDTH))
        y = min(self.root.winfo_y()+anchor-3, self.root.winfo_screenheight()-self.menu.height)
        self.menu.place(x, max(0, y))

    def menu_closed(self):
        self.menu = None
        if self.menu_position:
            x, y = self.menu_position
            self.root.geometry(f"+{x}+{y}")
            self.menu_position = None
            self.root.update_idletasks()
            self.position_compose()
        if self.caption:
            self.position_caption()
            self.caption.deiconify()

    def context_menu(self, event):
        self.dropdown()

    def toggle_screen(self):
        if self.client.screen.is_set():
            self.client.set_screen()
            self.last_draw = None
            if not self.voice and not self.popup:
                # Allow the sender to deliver screen_end before closing the session.
                self.root.after(1500, self.close_if_unused)
            return
        self.choose_monitor()

    def choose_monitor(self, screenshot=False):
        try:
            import mss
            with mss.MSS() as capture:
                monitors = [dict(monitor) for monitor in capture.monitors[1:]]
        except Exception as exc:
            self.show_popup()
            self.append("Status", "Screen capture: " + str(exc))
            return
        if not monitors:
            self.show_popup()
            self.append("Status", "No monitors were found.")
            return
        picker = tk.Toplevel(self.root, bg=BG)
        picker.title("Take screenshot" if screenshot else "Share screen")
        picker.attributes("-topmost", True)
        picker.resizable(False, False)
        tk.Label(picker, text="Choose a monitor for the screenshot" if screenshot else "Choose a monitor to share", bg=BG, fg=FG,
                 font=("Segoe UI", 11, "bold")).pack(padx=16, pady=(14, 8))
        selected = tk.IntVar(value=1)
        for index, monitor in enumerate(monitors, 1):
            tk.Radiobutton(picker, text=f"Monitor {index}  ·  {monitor['width']} × {monitor['height']}",
                           variable=selected, value=index, bg=BG, fg=FG, selectcolor="#303852",
                           activebackground=BG, activeforeground=FG).pack(anchor="w", padx=16)
        tk.Label(picker, text="Preview locally before sending." if screenshot else "Screen frames will be sent to Gemini.", bg=BG,
                 fg="#a6b0c8").pack(padx=16, pady=8)
        def start():
            index = selected.get()
            picker.destroy()
            if screenshot:
                self.take_screenshot(index)
            else:
                self.client.set_screen(index)
                self.last_draw = None
        tk.Button(picker, text="Capture" if screenshot else "Share screen", command=start, bg="#5279e8", fg="white",
                  relief="flat").pack(fill="x", padx=16, pady=(0, 14))

    def take_screenshot(self, index):
        self.root.withdraw()
        if self.popup:
            self.popup.withdraw()
        if self.caption:
            self.caption.withdraw()
        def capture():
            try:
                import mss
                with mss.MSS() as grabber:
                    shot = grabber.grab(grabber.monitors[index])
                    image = Image.frombytes("RGB", shot.size, shot.rgb)
            except Exception as exc:
                self.root.deiconify()
                self.show_popup()
                self.append("Status", "Screenshot: " + str(exc))
                return
            finally:
                self.root.deiconify()
                if self.popup:
                    self.popup.deiconify()
                if self.caption:
                    self.caption.deiconify()
            self.preview_screenshot(image)
        self.root.after(250, capture)

    def preview_screenshot(self, image):
        window = tk.Toplevel(self.root, bg=BG)
        window.title("Screenshot preview")
        window.attributes("-topmost", True)
        preview = image.copy()
        preview.thumbnail((440, 270))
        photo = ImageTk.PhotoImage(preview, master=window)
        label = tk.Label(window, image=photo, bg=BG)
        label.image = photo
        label.pack(padx=12, pady=12)
        actions = tk.Frame(window, bg=BG)
        actions.pack(fill="x", padx=12, pady=(0, 12))
        def ask():
            self.show_popup()
            self.append("You", "Describe this screenshot.")
            try:
                self.client.send_snapshot(image.copy())
            except queue.Full:
                self.append("Status", "Message queue is full. Try again.")
            window.destroy()
        def save():
            path = filedialog.asksaveasfilename(parent=window, defaultextension=".png",
                                                filetypes=[("PNG image", "*.png")])
            if path:
                image.save(path)
        tk.Button(actions, text="Ask pet", command=ask, state="disabled" if self.client.screen.is_set() else "normal").pack(side="left")
        tk.Button(actions, text="Save", command=save).pack(side="left", padx=6)
        tk.Button(actions, text="Close", command=window.destroy).pack(side="right")

    def close_if_unused(self):
        if (not self.voice and not self.popup and not self.compose and not self.caption
                and not self.client.screen.is_set()):
            self.client.close()

    def close(self):
        if self.menu:
            self.menu.close()
        self.client.close()
        self.root.destroy()


def main():
    pet = DesktopPet()
    pet.root.mainloop()


if __name__ == "__main__":
    main()
