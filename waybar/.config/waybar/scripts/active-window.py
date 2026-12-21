"""Provide the staged Waybar window card with Hyprland 0.57 state."""

import json
import os
import re
import select
import socket
import subprocess
import sys
import time
import unicodedata

ADDRESS = re.compile(r"0x[1-9a-f][0-9a-f]*", re.IGNORECASE)
APPS = {
    "com.mitchellh.ghostty": "Terminal",
    "foot": "Terminal",
    "kitty": "Terminal",
    "alacritty": "Terminal",
}
IPC_ERRORS = (OSError, ValueError, subprocess.SubprocessError)


def hyprctl(*args, check=True):
    return subprocess.run(
        ["hyprctl", *args],
        check=check, capture_output=True, text=True, timeout=1,
    )


def active_window():
    window = json.loads(hyprctl("-j", "activewindow").stdout)
    return window if isinstance(window, dict) else {}


def identity(window):
    address = window.get("address")
    pid = window.get("pid")
    if isinstance(address, str) and ADDRESS.fullmatch(address) and type(pid) is int and pid > 0:
        return address.lower(), pid
    return None


def single_line(value):
    return " ".join(value.split())


def truncate(line):
    if len(line) <= 45:
        return line
    end = 42
    while end and (
        unicodedata.category(line[end]).startswith("M")
        or line[end] == "\u200d"
        or line[end - 1] == "\u200d"
    ):
        end -= 1
    return line[:end].rstrip() + "..."


def editor_metadata(address, pid):
    endpoint = os.environ.get("WAYBAR_EDITOR_METADATA_SOCKET")
    if not endpoint:
        return {}
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(0.15)
            conn.connect(endpoint)
            query = {"address": address, "pid": pid,
                     "instance": os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "")}
            conn.sendall(json.dumps(query).encode() + b"\n")
            with conn.makefile("rb") as reply:
                data = json.loads(reply.readline(4096))
        if isinstance(data, dict) and all(data.get(k) == v for k, v in query.items()):
            return data
    except (OSError, ValueError):
        pass
    return {}


def describe(window, metadata):
    if (target := identity(window)) is None:
        return {}
    address, pid = target
    window_class = window.get("class") or window.get("initialClass") or ""
    title = window.get("title") or ""
    app = APPS.get(window_class.casefold(), window_class)
    line = " · ".join(part for value in (app, title) if (part := single_line(value)))
    line = truncate(line)
    details = []
    branch = metadata.get("branch")
    if isinstance(branch, str) and (branch := single_line(branch)):
        details.append(f"branch: {branch}")
    if metadata.get("buffer_modified") is True:
        details.append("modified")
    if metadata.get("git_dirty") is True:
        details.append("Git changes")
    tooltip = [text for text in (title, f"Class: {window_class}" if window_class else "") if text]
    return {"address": address, "pid": pid, "line": line or "Window",
            "details": " · ".join(details), "tooltip": "\n".join(tooltip)}


def ipc_socket(name):
    path = os.path.join(os.environ["XDG_RUNTIME_DIR"], "hypr",
                        os.environ["HYPRLAND_INSTANCE_SIGNATURE"], name)
    conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        conn.settimeout(1)
        conn.connect(path)
        return conn
    except OSError:
        conn.close()
        raise


def current_window():
    with ipc_socket(".socket.sock") as conn:
        conn.sendall(b"j/activewindow")
        with conn.makefile("rb") as reply:
            window = json.load(reply)
    return window if isinstance(window, dict) else {}


EVENTS = {b"workspacev2", b"focusedmon", b"focusedmonv2", b"activespecial",
          b"activewindow", b"activewindowv2", b"windowtitlev2", b"closewindow"}


def updates(events, interval):
    # Subscribe before the first snapshot. Collapse queued events, retaining
    # incomplete lines so a split socket read never loses a focus change.
    pending = b""
    while True:
        yield
        deadline = time.monotonic() + interval
        refresh = False
        while True:
            wait = 0 if refresh else max(0, deadline - time.monotonic())
            if not select.select([events], [], [], wait)[0]:
                break
            chunk = events.recv(65536)
            if not chunk:
                raise ConnectionError("Hyprland disconnected")
            *lines, pending = (pending + chunk).split(b"\n")
            refresh |= any(line.partition(b">>")[0] in EVENTS for line in lines)
            if time.monotonic() >= deadline:
                break


def watch():
    previous = None
    metadata_enabled = bool(os.environ.get("WAYBAR_EDITOR_METADATA_SOCKET"))
    while True:
        try:
            with ipc_socket(".socket2.sock") as events:
                for _ in updates(events, 0.4 if metadata_enabled else 30):
                    window = current_window()
                    target = identity(window)
                    card = describe(window, {})
                    if not previous or target != identity(previous) or card.get("line") != previous.get("line"):
                        if card != previous:
                            print(json.dumps(card), flush=True)
                            previous = card
                    if target and metadata_enabled:
                        metadata = editor_metadata(*target)
                        if select.select([events], [], [], 0)[0]:
                            continue
                        card = describe(window, metadata)
                    if card != previous:
                        print(json.dumps(card), flush=True)
                        previous = card
        except BrokenPipeError:
            return
        except IPC_ERRORS:
            time.sleep(0.25)


def action_code(action, address, pid):
    if identity({"address": address, "pid": pid}) is None:
        raise ValueError("Invalid Hyprland window identity")
    if action == "close":
        # Compare and close in the same compositor request. Never close a newly
        # focused window just because it replaced the displayed one.
        return (
            f'local target = hl.get_window("address:{address}"); '
            f'local active = hl.get_active_window(); '
            f'if target and target.pid == {pid} and active and active.address == target.address '
            'then hl.dispatch(hl.dsp.window.close({ window = target })) end'
        )
    if action == "focus":
        return (
            f'local target = hl.get_window("address:{address}"); '
            f'if target and target.pid == {pid} '
            'then hl.dispatch(hl.dsp.focus({ window = target })) end'
        )
    raise ValueError("Unknown window action")


def eval_lua(code):
    result = hyprctl("eval", code, check=False)
    reply = result.stdout.strip() or result.stderr.strip()
    if "eval is only supported with the lua config manager" in reply.lower():
        return False
    if result.returncode or reply.lower().startswith(("error", "lua error")):
        raise ValueError(reply or "Hyprland IPC request failed")
    return True


def window_action(action, address, pid):
    if eval_lua(action_code(action, address, pid)):
        return

    # Legacy Hyprland cannot perform the check and dispatch in one request.
    # Pass the captured address to closewindow even after checking focus.
    target = (address.lower(), pid)
    if action == "close":
        if identity(active_window()) == target:
            hyprctl("dispatch", "closewindow", f"address:{address}")
    else:
        clients = json.loads(hyprctl("-j", "clients").stdout)
        if any(identity(client) == target for client in clients):
            hyprctl("dispatch", "focuswindow", f"address:{address}")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["watch"]:
            watch()
        else:
            action, address, pid = sys.argv[1:]
            window_action(action, address, int(pid))
    except (BrokenPipeError, KeyboardInterrupt):
        pass
    except IPC_ERRORS as error:
        sys.exit(str(error))
