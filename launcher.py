"""Double-click launcher for ORBits."""
import logging
import os
from pathlib import Path
import queue
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

from dotenv import load_dotenv, set_key


def settings_path():
    if getattr(sys, "frozen", False):
        adjacent = Path(sys.executable).resolve().parent / ".env"
        if adjacent.is_file():
            return adjacent
    else:
        local = Path(__file__).resolve().parent / ".env"
        if local.is_file():
            return local
    data_dir = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".config"))
    current = data_dir / "ORBits" / ".env"
    legacy = data_dir / "ScreenAssistant" / ".env"
    return legacy if legacy.is_file() and not current.is_file() else current


def available_port():
    preferred = int(os.environ.get("SCREEN_ASSISTANT_PORT", "8000"))
    for port in range(preferred, min(preferred + 20, 65536)):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No local port is available.")


def wait_ready(port, thread):
    for _ in range(150):
        if not thread.is_alive():
            break
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=0.3) as response:
                return response.status == 200
        except OSError:
            time.sleep(0.2)
    return False


def main():
    config_path = settings_path()
    log_dir = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".config")) / "ORBits"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=log_dir / "assistant.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    load_dotenv(config_path)
    if "--pet" in sys.argv:
        from app.desktop_pet import main as pet_main
        pet_main()
        return

    smoke = "--smoke-test" in sys.argv
    from app.tray import acquire_instance, release_instance, make_tray
    instance = True if smoke else acquire_instance()
    if instance is None:
        return
    if smoke:
        os.environ["DEMO_MODE"] = "true"
    port = available_port()
    os.environ["SCREEN_ASSISTANT_PORT"] = str(port)
    import uvicorn
    from app.main import app
    from app.pet_control import start_pet, stop_pet, pet_status

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
                                          log_config=None, loop="asyncio", http="h11", ws="websockets"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    if not wait_ready(port, thread):
        raise RuntimeError("The local server could not start. See assistant.log.")
    url = f"http://127.0.0.1:{port}"
    if smoke:
        tray = None
        try:
            start_pet()
            time.sleep(4)
            if not pet_status()["running"]:
                raise RuntimeError("The desktop pet could not start.")
            tray = make_tray(queue.Queue())
            ready = threading.Event()
            def setup(icon):
                icon.visible = True
                ready.set()
            tray.run_detached(setup)
            if not ready.wait(10):
                raise RuntimeError("The notification-area icon could not start.")
            logging.info("Smoke test passed on port %s", port)
        finally:
            if tray:
                tray.stop()
            stop_pet()
            server.should_exit = True
            thread.join(10)
        return

    import tkinter as tk
    from tkinter import messagebox, ttk

    root = tk.Tk()
    root.withdraw()
    actions = queue.Queue()
    tray = make_tray(actions)

    def settings():
        dialog = tk.Toplevel(root)
        dialog.title("Gemini settings")
        if os.name == "nt":
            dialog.attributes("-toolwindow", True)
        dialog.lift()
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=16)
        frame.pack()
        ttk.Label(frame, text="Gemini API key").pack(anchor="w")
        key = ttk.Entry(frame, width=42, show="*")
        key.insert(0, os.getenv("GEMINI_API_KEY", ""))
        key.pack(fill="x", pady=(2, 10))
        ttk.Label(frame, text="Gemini Live model").pack(anchor="w")
        model = ttk.Entry(frame, width=42)
        model.insert(0, os.getenv("GEMINI_MODEL", "gemini-4-live"))
        model.pack(fill="x", pady=(2, 10))
        def save():
            if not key.get().strip() or not model.get().strip():
                messagebox.showerror("Settings", "Enter an API key and model.", parent=dialog)
                return
            config_path.parent.mkdir(parents=True, exist_ok=True)
            for name, value in (("GEMINI_API_KEY", key.get().strip()),
                                ("GEMINI_MODEL", model.get().strip()), ("DEMO_MODE", "false")):
                set_key(str(config_path), name, value)
            root.restart_requested = True
            root.quit()
        ttk.Button(frame, text="Save and restart", command=save).pack(fill="x")

    root.restart_requested = False
    def process_actions():
        try:
            while True:
                action = actions.get_nowait()
                if isinstance(action, tuple) and action[0] == "select_pet":
                    from app.pet_assets import select_pet
                    from app.pet_control import pet_status
                    from app.tray import tray_image
                    was_running = pet_status()["running"]
                    select_pet(action[1])
                    if was_running:
                        stop_pet()
                        start_pet()
                    tray.icon = tray_image()
                elif isinstance(action, tuple) and action[0] == "aura":
                    from app.pet_appearance import save_aura
                    save_aura(action[1])
                elif action == "custom_aura":
                    from tkinter import colorchooser
                    from app.pet_appearance import DEFAULT, read_aura, save_aura
                    color = colorchooser.askcolor(color=read_aura() or DEFAULT, parent=root,
                                                  title="Choose pet aura color")[1]
                    if color:
                        save_aura(color)
                elif action == "show_pet":
                    start_pet()
                elif action == "hide_pet":
                    stop_pet()
                elif action == "dashboard":
                    webbrowser.open(url)
                elif action == "settings":
                    settings()
                elif action == "quit":
                    root.quit()
                    return
        except queue.Empty:
            pass
        except Exception:
            logging.exception("Tray action failed")
        root.after(100, process_actions)
    tray.run_detached()
    root.after(100, process_actions)
    try:
        root.mainloop()
    finally:
        tray.stop()
        stop_pet()
        server.should_exit = True
        thread.join(10)
        root.destroy()
        release_instance(instance)
    if root.restart_requested:
        command = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(__file__).resolve())]
        subprocess.Popen(command)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("Launcher failed")
        if "--smoke-test" not in sys.argv:
            from tkinter import messagebox
            messagebox.showerror("ORBits", "Could not start. Check ORBits/assistant.log in your local app data folder.")
        raise
