"""Stream quota, Codex activity and Hyprland drawer state to Waybar."""

import json
import os
from pathlib import Path
import selectors
import socket
import shutil
import subprocess
import time

from codex_activity import Activity

APP = shutil.which("mikocodex") or Path.home() / "dev/projects/rust/mikocodex/target/release/mikocodex"
if not os.access(APP, os.X_OK):
    print(json.dumps({"text": ""}), flush=True)
    raise SystemExit
HYPR = Path(os.environ["XDG_RUNTIME_DIR"]) / "hypr" / os.environ["HYPRLAND_INSTANCE_SIGNATURE"]


def display(quota, windows, working):
    entry = dict(quota, working=working)
    if windows:
        entry["class"] = "active"
    print(json.dumps(entry), flush=True)


def watch():
    with socket.socket(socket.AF_UNIX) as events, selectors.DefaultSelector() as selector:
        events.connect(str(HYPR / ".socket2.sock"))
        selector.register(events, selectors.EVENT_READ)
        clients = json.loads(subprocess.check_output(["hyprctl", "-j", "clients"]))
        windows = {c["address"].removeprefix("0x") for c in clients if c["class"] == "mikocodex"}
        activity = Activity()
        working = activity.working()
        check = time.monotonic() + 1
        quota = json.loads(subprocess.check_output([APP, "json"]))
        display(quota, windows, working)
        pending = b""
        due = 0
        refresh = None
        while True:
            if refresh is None and time.monotonic() >= due:
                # Keep processing drawer events while the quota probe runs.
                refresh = subprocess.Popen([APP, "refresh"], stdout=subprocess.DEVNULL)
                selector.register(os.pidfd_open(refresh.pid), selectors.EVENT_READ)
            if time.monotonic() >= check:
                busy = activity.working()
                check = time.monotonic() + 1
                if busy != working:
                    working = busy
                    display(quota, windows, working)
            timeout = max(0, (check if refresh else min(check, due)) - time.monotonic())
            for key, _ in selector.select(timeout):
                if key.fileobj is not events:
                    selector.unregister(key.fd)
                    os.close(key.fd)
                    refresh.wait()
                    refresh = None
                    due = time.monotonic() + 240
                    quota = json.loads(subprocess.check_output([APP, "json"]))
                    display(quota, windows, working)
                    continue

                chunk = events.recv(8192)
                if not chunk:
                    return
                *lines, pending = (pending + chunk).split(b"\n")
                active = bool(windows)
                for line in lines:
                    event, _, data = line.decode(errors="replace").partition(">>")
                    fields = data.split(",", 3)
                    if event == "openwindow" and fields[2:3] == ["mikocodex"]:
                        windows.add(fields[0])
                    elif event == "closewindow":
                        windows.discard(fields[0])
                if active != bool(windows):
                    display(quota, windows, working)


if __name__ == "__main__":
    watch()
