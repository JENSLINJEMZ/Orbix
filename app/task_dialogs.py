"""Local review for persistent notes and requests from stdio clients."""
import json
import tkinter as tk
from tkinter import messagebox

from . import task_store


def dialog(panel, title, body, editable=False):
    window = tk.Toplevel(panel, bg="#181a21")
    window.title(title)
    window.transient(panel)
    window.grab_set()
    text = tk.Text(window, width=62, height=15, wrap="word", bg="#292e3d",
                   fg="#f4f5ff", insertbackground="white")
    scroll = tk.Scrollbar(window, command=text.yview)
    text.config(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    text.pack(padx=10, pady=10, expand=True, fill="both")
    text.insert("1.0", body)
    if not editable:
        text.config(state="disabled")
    return window, text


def memory(panel):
    window, text = dialog(panel, "Local memory · Save only non-sensitive notes", task_store.notes(), True)

    def save():
        try:
            task_store.notes(text.get("1.0", "end-1c"))
        except ValueError as exc:
            messagebox.showerror("Memory", str(exc), parent=window)
            return
        window.destroy()

    def insert():
        panel.goal.insert("end", "\n" + text.get("1.0", "end-1c"))
        window.destroy()

    tk.Button(window, text="Save locally", command=save).pack(side="left")
    tk.Button(window, text="Insert into instruction", command=insert).pack(side="left")
    tk.Button(window, text="Delete saved memory",
              command=lambda: (task_store.notes(""), window.destroy())).pack(side="left")


def inbox(panel):
    row = task_store.pending()
    if not row:
        panel.status.set("No pending MCP requests.")
        return
    key, tool = row["id"], row["tool"]
    if tool != "decision" and not panel.snapshot:
        panel.status.set("Choose a mode and scan a window before reviewing this request.")
        return
    if tool == "ocr" and not panel.ocr_text:
        panel.status.set("Read the selected window locally before sharing its text.")
        return
    result = None
    if tool == "app":
        result = panel.windows[panel.handle]["app"]
    elif tool == "ocr":
        result = panel.ocr_text
    elif tool == "controls":
        result = [{k:c[k] for k in ("app","kind","label","rect")} for c in panel.snapshot["controls"]]
    body = f'External {tool} request · suggested mode {row["mode"]}\n\n{row["body"]}'
    if result is not None:
        body += "\n\nShare this exact result with the requesting client?\n" + json.dumps(result, ensure_ascii=False)
    window, _ = dialog(panel, "ORBits · Review external request", body)
    token = panel.stop_event

    def respond(yes):
        window.destroy()
        if tool != "decision" and (token.is_set() or token is not panel.stop_event):
            return
        if tool == "decision":
            task_store.update(key, ("pending",), "answered", yes)
        elif not yes:
            task_store.update(key, ("pending",), "declined")
        elif result is not None:
            task_store.update(key, ("pending",), "shared", result)
        elif task_store.update(key, ("pending",), "review"):
            panel.end_dictation()
            panel.add_window.config(state="disabled")
            panel.refresh.config(state="disabled")
            panel.external = key
            panel.single = tool == "action"
            panel.goal.delete("1.0","end")
            panel.goal.insert("1.0", row["body"])
            panel.status.set("External instruction loaded. Review it and choose Plan.")
            panel.watch_request(key)

    label = "Share result" if result is not None else "Yes" if tool == "decision" else "Load for review"
    tk.Button(window, text=label, command=lambda: respond(True)).pack(side="left")
    tk.Button(window, text="No", command=lambda: respond(False)).pack(side="left")
