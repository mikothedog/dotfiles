"""Provide memory, battery and system-control modules for Waybar."""

from html import escape
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile


CONFIG_DIR = Path(__file__).resolve().parent
INTEGRATIONS = CONFIG_DIR / "right-group-integrations.json"
POWER_SUPPLIES = Path("/sys/class/power_supply")
POWER_TOOLTIP = "Power Menu · System Actions"
NIGHT_ICON = "󰖔"


def emit(text, tooltip="", state=""):
    print(json.dumps({"text": text, "tooltip": tooltip, "class": state}), flush=True)


def gib(kib, compact=False):
    value = f"{kib / 1024**2:.1f}"
    return (value.removesuffix(".0") if compact else value) + "G"


def memory():
    try:
        fields = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            name, _, value = line.partition(":")
            if name in ("MemTotal", "MemAvailable"):
                fields[name] = int(value.split()[0])
        total = fields["MemTotal"]
        used = total - fields["MemAvailable"]
    except (OSError, KeyError, ValueError, IndexError):
        emit("MEM —", "Memory information unavailable", "unavailable")
        return
    try:
        rows = subprocess.run(("ps", "-e", "-o", "rss=,comm=", "--sort=-rss"),
                              capture_output=True, text=True, errors="replace",
                              check=True, timeout=2).stdout.splitlines()
        consumers = []
        for row in rows:
            rss, name = row.strip().split(maxsplit=1)
            kib = int(rss)
            if kib == 0:
                break
            size = gib(kib) if kib >= 1024**2 else f"{kib / 1024:.1f} MiB"
            consumers.append(f"{escape(name)} · {size}")
            if len(consumers) == 3:
                break
        tooltip = "Largest resident memory consumers\n" + "\n".join(consumers)
    except (OSError, ValueError, subprocess.SubprocessError):
        tooltip = "Resident memory consumers unavailable"
    emit(f"MEM {gib(used)} / {gib(total, compact=True)}", tooltip)


def battery():
    for name in ("BAT0", "BAT1"):
        try:
            supply = POWER_SUPPLIES / name
            capacity = int((supply / "capacity").read_text())
            if not 0 <= capacity <= 100:
                continue
        except (OSError, ValueError):
            continue
        try:
            status = (supply / "status").read_text().strip()
        except OSError:
            status = ""
        emit(f"{capacity}%", escape(" · ".join(filter(None, (name, status)))))
        return
    emit("")


def read_mapping(path):
    try:
        value = json.loads(path.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def command(value):
    if (isinstance(value, list) and value
            and all(isinstance(arg, str) and "\0" not in arg for arg in value)
            and value[0]):
        return [os.path.expanduser(value[0]), *value[1:]]
    return None


def integration(name, *keys):
    section = read_mapping(INTEGRATIONS).get(name)
    if not isinstance(section, dict):
        return ()
    args = tuple(command(section.get(key)) for key in keys)
    if all(args):
        return args
    return ()


def calendar_button(action):
    button = action.removeprefix("open-")
    marker = CONFIG_DIR / ".calendar-button"
    if action.startswith("open-"):
        marker.write_text(button)
        app = Path.home() / "dev/projects/rust/mikocal/target/release/mikocal"
        os.execl(app, str(app))

    # Both buttons present the same single-instance GTK application.
    try:
        selected = marker.read_text()
    except FileNotFoundError:
        selected = "calendar"
    active = selected == button and subprocess.run(
        ["pgrep", "-u", str(os.getuid()), "-x", "mikocal"],
        stdout=subprocess.DEVNULL,
    ).returncode == 0
    icon = "󰅐" if button == "calendar" else "󰃭"
    emit(icon, button.title(), "active" if active else "inactive")


def night_mode(toggle=False):
    style = CONFIG_DIR.parent / "style.css"
    light = 'light.css' in style.read_text()
    if toggle:
        theme = "dark" if light else "light"
        with NamedTemporaryFile("w", dir=style.parent, delete=False) as tmp:
            tmp.write(f'@import "style/{theme}.css";\n@import "style/base.css";\n')
        os.replace(tmp.name, style)
    else:
        emit(NIGHT_ICON if light else "󰖙", "Switch to dark mode" if light else "Switch to light mode")


def power_menu(open_menu=False):
    configured = integration("power_menu", "open")
    args = configured[0] if configured else ["wlogout"]
    executable = CONFIG_DIR / args[0] if "/" in args[0] else args[0]
    available = shutil.which(executable) is not None
    if not open_menu:
        detail = "" if available else "\nPower menu unavailable"
        emit("[POWER]", POWER_TOOLTIP + detail, "ready" if available else "unavailable")
    elif available:
        os.chdir(CONFIG_DIR)
        os.execvp(args[0], args)


if __name__ == "__main__":
    actions = {
        "memory": memory, "battery": battery,
        "night-mode": night_mode, "toggle-night-mode": lambda: night_mode(toggle=True),
        "power-menu": power_menu, "open-power-menu": lambda: power_menu(open_menu=True),
    }
    try:
        action = sys.argv[1]
        if action in ("calendar", "agenda", "open-calendar", "open-agenda"):
            calendar_button(action)
        else:
            actions[action]()
    except BrokenPipeError:
        sys.exit(0)
