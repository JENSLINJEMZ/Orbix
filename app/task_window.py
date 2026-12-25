"""Local control panel for explicitly selected windows."""
import ctypes
import os
import queue
import threading
import tkinter as tk

from .window_agent import access, check_target, foreground, propose, combine
from . import task_store, task_dialogs
from .agent_contracts import ActionKind, ActionRequest, ExecutionMode as Mode
from .safety_policy import AuthorizationContext, Permission, authorize_action

BG, FG, CARD = "#181a21", "#f4f5ff", "#292e3d"


class TaskWindow(tk.Toplevel):
    def __init__(self, root, pet):
        super().__init__(root, bg=BG)
        self.title("ORBits  /  Desktop tasks")
        self.geometry("610x620")
        self.minsize(520, 510)
        self.stop_event = threading.Event()
        self.snapshot = self.plan = None
        self.pet = pet
        self.listening = self.owns_mic = False
        self.external = None
        self.planning = False
        self.protocol("WM_DELETE_WINDOW", self.close_panel)
        self.mode = tk.StringVar(self, Mode.DRY_RUN.value)
        self.cloud = tk.BooleanVar(self)
        self.status = tk.StringVar(self, "Select a window to begin.")
        self.bind("<Destroy>", lambda e: self.stop_event.set() if e.widget is self else None)
        self.bind("<Escape>", lambda e: self.stop())

        def row():
            bar = tk.Frame(self, bg=BG)
            bar.pack(fill="x", padx=16, pady=5)
            return bar

        def button(bar, label, command, color=CARD):
            b = tk.Button(bar, text=label, command=command, bg=color, fg=FG,
                          relief="flat", padx=10, pady=5)
            b.pack(side="left", padx=2)
            return b

        bar = row()
        button(bar, "Allow window scan", self.select, "#394c84")
        button(bar, "Stop & clear", self.stop, "#813d4a")
        button(bar, "Use last voice / chat", self.use_last)
        self.mic = button(bar, "Dictate", self.dictate)
        bar = row()
        self.add_window = button(bar, "Add window", lambda: self.select(True))
        self.ocr = button(bar, "Read last window locally", self.read_text)
        button(bar, "Memory", lambda: task_dialogs.memory(self))
        button(bar, "MCP inbox", self.open_inbox)
        tk.Label(row(), text="Switch to the target within 4 seconds. Reads accessible buttons and edit locations.",
                 bg=BG, fg=FG).pack(anchor="w")
        bar = row()
        for mode in Mode:
            tk.Radiobutton(bar, text=mode.value.replace("_", " ").title(), value=mode.value,
                           variable=self.mode, command=self.stop, bg=BG, fg=FG,
                           selectcolor=CARD).pack(side="left")
        tk.Checkbutton(row(), text="Send instruction and button labels to Gemini for planning",
                       variable=self.cloud, command=self.stop, bg=BG, fg=FG,
                       selectcolor=CARD).pack(anchor="w")
        tk.Label(row(), text="Local steps, one per line  •  3 for a button, 4 Hello to replace field 4",
                 bg=BG, fg="#abb8df").pack(anchor="w")
        self.goal = tk.Text(self, height=3, bg=CARD, fg=FG, insertbackground=FG, wrap="word")
        self.goal.pack(fill="x", padx=18)
        bar = row()
        self.preview = button(bar, "Plan", self.prepare)
        self.next_button = button(bar, "Next", self.advance, "#394c84")
        self.pause = button(bar, "Pause", self.toggle)
        self.batch = button(bar, "Review sequence", self.review_sequence)
        self.refresh = button(bar, "Revise", self.revise)
        tk.Label(row(), textvariable=self.status, bg=BG, fg="#adc1ff", wraplength=480,
                 justify="left").pack(anchor="w")
        self.log = tk.Text(self, bg=CARD, fg=FG, wrap="word", state="disabled", padx=8, pady=8)
        self.log.pack(fill="both", expand=True, padx=18, pady=8)
        self.stop()

    def close_panel(self):
        self.stop()
        self.destroy()

    def open_inbox(self):
        if self.external or self.plan or self.planning:
            self.status.set("Finish or stop the current task before loading another.")
            return
        task_dialogs.inbox(self)

    def watch_request(self, key):
        if self.external != key:
            return
        try:
            active = task_store.active(key)
        except task_store.sqlite3.Error:
            active = False
        if not active:
            self.external = None
            self.stop()
            self.status.set("External request withdrawn or expired.")
            return
        self.after(200, lambda: self.watch_request(key))

    def finish_request(self, state):
        if self.external:
            self.refresh.config(state="normal")
            try:
                task_store.update(self.external, ("review",), state)
            except task_store.sqlite3.Error:
                self.status.set("Could not update MCP status.")
            self.external = None

    def dictate(self):
        if self.listening:
            self.end_dictation()
            return
        if self.plan or self.planning or self.external or not self.snapshot:
            self.status.set("Scan a window first, or choose Revise to change an active plan.")
            return
        self.listening = True
        self.owns_mic = not self.pet.voice
        if self.owns_mic:
            self.pet.set_voice(True)
        self.mic.config(text="End dictation")
        self.status.set("Listening via Gemini Live. Review the transcript before planning.")

    def voice_event(self, kind, text):
        if not self.listening:
            return
        if kind == "user_transcript":
            self.goal.insert("end", text)
            self.goal.see("end")
        elif kind in ("turn_complete", "pet_error", "error", "pet_disconnected"):
            self.end_dictation()

    def end_dictation(self):
        if self.owns_mic and self.pet.voice:
            self.pet.set_voice(False)
        self.listening = self.owns_mic = False
        self.mic.config(text="Dictate")

    def revise(self):
        if not self.windows or self.external:
            return
        goal = self.goal.get("1.0", "end-1c")
        windows, context = self.windows, self.context
        self.stop()
        if not self.cloud.get():
            goal = ""
        self.goal.insert("1.0", goal)
        self.stop_event = threading.Event()
        self.watch_escape(self.stop_event)
        self.status.set("Prior approvals cleared. Refreshing selected windows…")

        def refresh(stop):
            current = {}
            for handle, previous in windows.items():
                value = access(handle, stop, context=context)
                if value["identity"] != previous["identity"]:
                    raise InterruptedError()
                current[handle] = value
            return current

        def updated(current):
            self.windows = current
            self.show_controls(current[self.handle])
            self.status.set("Check the updated control numbers and revise your instruction.")

        self.run(refresh, updated, "Window changed or closed. Select the target again.")

    def use_last(self):
        if not self.snapshot or self.plan:
            return
        for role, text in reversed(self.pet.history):
            if role == "You":
                self.goal.delete("1.0", "end")
                self.goal.insert("1.0", text)
                return

    def watch_escape(self, token):
        if token.is_set():
            return
        if ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000:
            self.stop()
            return
        self.after(40, self.watch_escape, token)

    def write(self, message):
        self.log.config(state="normal")
        self.log.insert("end", message + "\n")
        self.log.see("end")
        self.log.config(state="disabled")

    def stop(self):
        self.stop_event.set()
        self.end_dictation()
        self.refresh.config(state="disabled")
        self.finish_request("cancelled")
        self.planning = False
        self.ocr_text = ""
        self.windows = {}
        self.add_window.config(state="disabled")
        self.ocr.config(state="disabled")
        self.approved = ()
        self.batch.config(state="disabled")
        if getattr(self, "review_dialog", None) and self.review_dialog.winfo_exists():
            self.review_dialog.destroy()
        self.snapshot = self.plan = None
        self.paused = False
        self.goal.delete("1.0", "end")
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")
        self.preview.config(state="disabled")
        self.next_button.config(state="disabled")
        self.pause.config(state="disabled", text="Pause")
        self.status.set("Window access off. Choose a mode, then allow a scan.")

    def later(self, callback):
        token = self.stop_event
        self.after(4000, lambda: None if token.is_set() else callback())

    def run(self, operation, done, error):
        token = self.stop_event
        results = queue.Queue()

        def worker():
            try:
                results.put((True, operation(token)))
            except Exception:
                results.put((False, None))

        def poll():
            if token.is_set():
                return
            if results.empty():
                self.after(50, poll)
                return
            ok, value = results.get()
            if ok:
                done(value)
            else:
                self.finish_request("failed")
                self.stop()
                self.status.set(error)

        threading.Thread(target=worker, daemon=True).start()
        poll()

    def select(self, append=False):
        self.end_dictation()
        if not append:
            self.stop()
        else:
            self.stop_event.set()
            self.refresh.config(state="disabled")
            self.ocr.config(state="disabled")
            self.snapshot = None
            self.add_window.config(state="disabled")
            self.preview.config(state="disabled")
        if os.name != "nt":
            self.status.set("Window control requires Windows.")
            return
        self.stop_event = threading.Event()
        self.watch_escape(self.stop_event)
        self.status.set("Switch to your target window now. Scanning in 4 seconds…")
        self.later(self.scan)

    def scan(self):
        handle = foreground()
        pid = ctypes.c_ulong()
        ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(handle), ctypes.byref(pid))
        if not handle or not pid.value or pid.value == os.getpid():
            self.stop()
            self.status.set("Select a window outside ORBits.")
            return
        self.handle = handle
        self.context = AuthorizationContext(Mode(self.mode.get()), {Permission.SCREEN_CAPTURE})
        self.status.set("Reading accessible controls…")
        context = self.context
        self.run(lambda stop: access(handle, stop, context=context), self.show_controls,
                 "Could not read this window. Check application permissions or select another window.")

    def show_controls(self, snapshot):
        self.refresh.config(state="normal")
        self.ocr_text = ""
        self.ocr.config(state="normal" if not snapshot.get("private", True) else "disabled")
        self.windows[self.handle] = snapshot
        self.snapshot = snapshot = combine(self.windows)
        self.add_window.config(state="normal")
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")
        self.status.set(f'{snapshot["app"]}  •  {len(snapshot["controls"])} accessible controls')
        for i, control in enumerate(snapshot["controls"]):
            self.write(f'{i}   {control["app"]}   {control["label"]!r}   {control["rect"]}')
        if snapshot["controls"]:
            self.preview.config(state="normal")
        self.lift()

    def read_text(self):
        from .local_ocr import read_window
        handle, context = self.handle, self.context
        identity = self.windows[handle]["identity"]
        self.ocr.config(state="disabled")
        self.status.set("Reading window locally…")
        self.run(lambda stop: read_window(handle, identity, context, stop),
                 self.show_ocr,
                 "OCR unavailable. Check the selected window and installed Windows languages.")

    def show_ocr(self, value):
        self.ocr_text = value
        self.write("Local OCR · " + (value or "No text found"))
        self.status.set("Local OCR complete.")

    def prepare(self):
        self.end_dictation()
        goal = self.goal.get("1.0", "end").strip()
        if not goal or len(goal) > 4000:
            self.status.set("Enter an instruction of 1–4000 characters.")
            return
        self.preview.config(state="disabled")
        self.status.set("Planning…")
        self.planning = True
        self.add_window.config(state="disabled")
        mode, snapshot, cloud = self.context.mode, self.snapshot, self.cloud.get()
        self.run(lambda stop: propose(goal, mode, snapshot, cloud), self.review,
                 "No valid plan. Check the control numbers or Gemini settings and scan again.")

    def review(self, plan):
        self.planning = False
        if self.external and self.single and len(plan.steps) != 1:
            self.finish_request("failed")
            self.stop()
            self.status.set("External action requests must contain exactly one step.")
            return
        self.plan = plan
        self.index = 0
        self.write("Plan  •  " + plan.mode.value)
        for step in plan.steps:
            self.write(step.step_id + "   " + step.instruction)
        if plan.mode == Mode.DRY_RUN:
            self.finish_request("previewed")
            self.add_window.config(state="normal")
            self.plan = None
            self.status.set("Preview complete. No actions sent.")
            self.preview.config(state="normal")
            return
        self.prompt()

    def prompt(self):
        self.batch.config(state="disabled")
        if self.index == len(self.plan.steps):
            self.finish_request("acknowledged")
            self.add_window.config(state="normal")
            self.approved = ()
            self.status.set("All steps acknowledged. Check the result in the target app.")
            self.preview.config(state="normal")
            self.plan = None
            return
        mode = self.plan.mode
        if mode == Mode.BACKGROUND and len(self.plan.steps) - self.index > 1:
            self.batch.config(state="normal")
        label = {Mode.GUIDE: "Show location", Mode.DRIVE: "Allow Drive step",
                 Mode.BACKGROUND: "Allow background step"}[mode]
        self.next_button.config(state="normal", text=label)
        self.pause.config(state="normal")
        self.status.set(f'{self.snapshot["app"]}  •  {self.index+1}/{len(self.plan.steps)}  '
                        + self.plan.steps[self.index].instruction)

    def review_sequence(self):
        dialog = self.review_dialog = tk.Toplevel(self)
        dialog.title("Review background actions")
        dialog.transient(self)
        dialog.configure(bg=BG)
        dialog.grab_set()
        dialog.bind("<Escape>", lambda e: self.stop())
        tk.Label(dialog, text=f'Allow these actions in {self.snapshot["app"]}?',
                 bg=BG, fg=FG, font=("Segoe UI", 12, "bold")).pack(pady=10)
        body = tk.Text(dialog, width=62, height=14, wrap="word", bg=CARD, fg=FG)
        scroll = tk.Scrollbar(dialog, command=body.yview)
        body.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        body.pack(padx=10, fill="both", expand=True)
        steps = self.plan.steps[self.index:]
        checks = []
        for step in steps:
            flag = tk.BooleanVar(dialog)
            checks.append(flag)
            box = tk.Checkbutton(body, text="Allow step " + step.step_id, variable=flag,
                                 bg=CARD, fg=FG, selectcolor=BG)
            body.window_create("end", window=box)
            body.insert("end", "  " + step.instruction + "\n\n")
        body.config(state="disabled")

        def start():
            if not all(flag.get() for flag in checks):
                dialog.bell()
                return
            dialog.destroy()
            self.approved = tuple(step.action.action_id for step in steps)
            self.advance()

        tk.Button(dialog, text="Run all checked steps in order", command=start,
                  bg="#394c84", fg=FG, relief="flat").pack(pady=10)
        tk.Label(dialog, text="Check every step to start. Press Esc to stop pending actions.",
                 bg=BG, fg=FG).pack(pady=5)

    def toggle(self):
        self.paused = not self.paused
        self.pause.config(text="Resume" if self.paused else "Pause")
        if self.paused:
            self.approved = ()
            self.next_button.config(state="disabled")
            self.batch.config(state="disabled")
            self.status.set("Paused. Remaining approvals cleared.")
        else:
            self.prompt()

    def advance(self):
        if self.paused or self.stop_event.is_set():
            return
        step, mode = self.plan.steps[self.index], self.plan.mode
        self.refresh.config(state="disabled")
        self.batch.config(state="disabled")
        if self.approved:
            if mode != Mode.BACKGROUND or self.approved[0] != step.action.action_id:
                self.stop()
                return
            self.approved = self.approved[1:]
        self.next_button.config(state="disabled")
        self.pause.config(state="disabled")
        if mode == Mode.DRIVE:
            self.status.set("Return to the selected window within 4 seconds. Other focus cancels the step.")
            self.later(lambda: self.dispatch(step, mode))
        else:
            self.dispatch(step, mode)

    def dispatch(self, step, mode):
        if self.external and not task_store.active(self.external):
            self.stop()
            return
        snapshot, context = self.snapshot, self.context
        handle = snapshot["controls"][step.action.parameters["control"]]["handle"]
        self.status.set("Checking target…")

        def send(stop):
            if mode == Mode.GUIDE:
                annotation = ActionRequest("guide", ActionKind.HIGHLIGHT, step.action.target)
                if not authorize_action(annotation, context).allowed:
                    raise PermissionError()
                current = access(handle, stop, context=context)
                target = check_target(snapshot, step, current)
                return target["rect"]
            approved = AuthorizationContext(mode, context.permissions | {Permission.DESKTOP_CONTROL},
                                            drive_consent=mode == Mode.DRIVE,
                                            confirmed=True, bound_control=True)
            access(handle, stop, snapshot=snapshot, step=step, context=approved)

        self.run(send, self.acknowledge, "Stopped. Target changed, access failed or result unknown. Check the app before retrying.")

    def acknowledge(self, rect):
        if not self.external:
            self.refresh.config(state="normal")
        if rect:
            x, y, width, height = rect
            tip = tk.Toplevel(self, bg="#334ba3")
            tip.overrideredirect(True)
            tip.attributes("-topmost", True)
            tk.Label(tip, text="▼  " + self.plan.steps[self.index].instruction[:50],
                     fg=FG, bg="#334ba3", padx=8, pady=5).pack()
            tip.geometry(f"+{x}+{y-32}")
            tip.after(2400, tip.destroy)
        self.write(f"Step {self.index+1}  •  " + ("Location shown" if rect else "Control acknowledged"))
        self.index += 1
        self.prompt()
        if self.approved:
            self.batch.config(state="disabled")
            self.next_button.config(state="disabled")
            token = self.stop_event
            pending = self.approved
            self.after(1200, lambda: self.continue_sequence(token, pending))

    def continue_sequence(self, token, pending):
        if not token.is_set() and pending == self.approved and not self.paused:
            self.advance()
