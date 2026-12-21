"""Provide memory, battery and system-control modules for Waybar."""

from html import escape
import heapq
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from tempfile import NamedTemporaryFile


CONFIG_DIR = Path(__file__).resolve().parent
POWER_SUPPLIES = Path("/sys/class/power_supply")
CALENDAR_ICON = "󰸗"  # calendar-month
AGENDA_ICON = "󰉹"  # format-list-bulleted
MOON_ICON = "󰖔"  # weather-night
SUN_ICON = "󰖙"  # weather-sunny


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
    consumers = []
    for kib, name in heapq.nlargest(3, resident_processes()):
        size = gib(kib) if kib >= 1024**2 else f"{kib / 1024:.1f} MiB"
        consumers.append(f"{escape(name)} · {size}")
    tooltip = "Largest resident memory consumers\n" + "\n".join(consumers)
    emit(f"MEM {gib(used)} / {gib(total, compact=True)}", tooltip)


def resident_processes():
    page_kib = os.sysconf("SC_PAGE_SIZE") // 1024
    for process in Path("/proc").iterdir():
        if not process.name.isdecimal():
            continue
        try:
            rss = int((process / "statm").read_text().split()[1])
            if rss:
                yield rss * page_kib, (process / "comm").read_text(errors="replace").strip()
        except (OSError, ValueError, IndexError):
            continue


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


def calendar_button(action, running=None):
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
    if running is None:
        running = subprocess.run(
            ["pgrep", "-u", str(os.getuid()), "-x", "mikocal"],
            stdout=subprocess.DEVNULL,
        ).returncode == 0
    active = running and selected == button
    icon = CALENDAR_ICON if button == "calendar" else AGENDA_ICON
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
        emit(MOON_ICON if light else SUN_ICON, "Switch to dark mode" if light else "Switch to light mode")


def watch_button(action):
    from watch import watch_files
    if action == "night-mode":
        watch_files([CONFIG_DIR.parent / "style.css"], night_mode)
    else:
        running = False

        def set_running(value):
            nonlocal running
            running = value

        watch_files([CONFIG_DIR / ".calendar-button"],
                    lambda: calendar_button(action, running),
                    app=("local.mikocal.app", set_running))


if __name__ == "__main__":
    actions = {
        "memory": memory, "battery": battery,
        "night-mode": night_mode, "toggle-night-mode": lambda: night_mode(toggle=True),
    }
    try:
        action = sys.argv[1]
        if sys.argv[1:] == ["memory", "watch"]:
            while True:
                memory()
                time.sleep(5)
        elif sys.argv[2:] == ["watch"]:
            watch_button(action)
        elif action in ("calendar", "agenda", "open-calendar", "open-agenda"):
            calendar_button(action)
        else:
            actions[action]()
    except BrokenPipeError:
        sys.exit(0)
