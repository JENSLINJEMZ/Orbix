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

from dotenv import load_dotenv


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
    if "--check-agent" in sys.argv:
        import asyncio
        from PIL import Image
        from app.local_ocr import recognize
        from app.task_window import Mode, propose
        from app.desktop_input import WindowsMouse
        sample = {"controls": [{"id": "test", "kind": "click", "label": "Test"}]}
        plan = propose("0", Mode.DRY_RUN, sample, False)
        if len(plan.steps) != 1 or not WindowsMouse:
            raise SystemExit(2)
        asyncio.run(recognize(Image.new("RGB", (128, 128), "white")))
        return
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
    from app.pet_settings_window import open_settings
    instance = True if smoke else acquire_instance()
    if instance is None:
        return
    if smoke:
        os.environ["DEMO_MODE"] = "true"
        os.environ["ORBIT_SMOKE_TEST"] = "true"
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

    root = tk.Tk()
    root.withdraw()
    actions = queue.Queue()
    tray = make_tray(actions)
    settings_window = None

    def show_settings():
        nonlocal settings_window
        if settings_window and settings_window.winfo_exists():
            settings_window.lift()
            settings_window.focus_force()
            return
        def changed():
            from app.tray import tray_image
            tray.icon = tray_image()
        settings_window = open_settings(root, changed)

    from app.pet_assets import selected_pet
    last_pet = selected_pet()
    next_pet_check = 0
    def process_actions():
        nonlocal last_pet, next_pet_check
        try:
            if time.monotonic() >= next_pet_check:
                current = selected_pet()
                if current != last_pet:
                    from app.tray import tray_image
                    tray.icon = tray_image()
                    last_pet = current
                next_pet_check = time.monotonic() + 1
            while True:
                action = actions.get_nowait()
                if isinstance(action, tuple) and action[0] == "select_pet":
                    from app.pet_assets import select_pet
                    from app.tray import tray_image
                    select_pet(action[1])
                    tray.icon = tray_image()
                elif action == "show_pet":
                    start_pet()
                elif action == "hide_pet":
                    stop_pet()
                elif action == "dashboard":
                    webbrowser.open(url)
                elif action == "dashboard_settings":
                    show_settings()
                elif action == "quit":
                    root.quit()
                    return
        except queue.Empty:
            pass
        except Exception:
            logging.exception("Tray action failed")
        root.after(100, process_actions)
    tray.run_detached()
    if not start_pet()["running"]:
        raise RuntimeError("The desktop pet could not start.")
    logging.info("Desktop pet shown at startup on port %s", port)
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


if __name__ == "__main__":
    try:
        main()
    except Exception:
        if "--check-agent" in sys.argv:
            raise SystemExit(1)
        logging.exception("Launcher failed")
        if "--smoke-test" not in sys.argv:
            from tkinter import messagebox
            messagebox.showerror("ORBits", "Could not start. Check ORBits/assistant.log in your local app data folder.")
        raise
