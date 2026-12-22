"""Provide memory, battery and system-control modules for Waybar."""

from html import escape
from contextlib import closing
from fcntl import flock, LOCK_EX
import heapq
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from tempfile import NamedTemporaryFile


CONFIG_DIR = Path(__file__).resolve().parent
POWER_SUPPLIES = Path("/sys/class/power_supply")
CALENDAR_ICON = "󰸗"  # calendar-month
TASK_ICON = "󰉹"  # format-list-bulleted
TASK_DB = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") / "mikotask/tasks.db"
TASK_BUS = "local.mikotask.app"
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


def launch(name):
    app = Path.home() / "dev/projects/rust" / name / "target/release" / name
    os.execl(app, str(app))


def toggle_mikotask():
    from gi.repository import Gio, GLib

    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    try:
        # Use the single GTK window's own close action, just like Ctrl+W.
        bus.call_sync(TASK_BUS, "/local/mikotask/app/window/1", "org.gtk.Actions",
                      "Activate", GLib.Variant("(sava{sv})", ("close", [], {})),
                      None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None)
    except GLib.Error as error:
        if not any(error.matches(Gio.dbus_error_quark(), code) for code in
                   (Gio.DBusError.NAME_HAS_NO_OWNER, Gio.DBusError.SERVICE_UNKNOWN)):
            raise
        launch("mikotask")


def task_tooltip():
    try:
        with closing(sqlite3.connect(TASK_DB.as_uri() + "?mode=ro", uri=True, timeout=0.2)) as db:
            rows = db.execute("""
                SELECT t.title, t.due_date FROM tasks t
                JOIN tasklists l ON l.id = t.list_id
                WHERE t.status = 'needsAction' AND NOT t.hidden AND NOT t.deleted AND NOT l.deleted
                ORDER BY t.due_date IS NULL, t.due_date, t.id DESC LIMIT 6
            """).fetchall()
    except sqlite3.Error:
        return "Tasks unavailable"
    lines = ["<b>Open tasks</b>"]
    for title, due in rows[:5]:
        label = " ".join(title.split()) or "Untitled"
        if len(label) > 60:
            label = label[:59] + "…"
        lines.append("• " + escape(label) + (" · " + escape(due[:10]) if due else ""))
    if len(rows) > 5:
        lines.append("…")
    return "\n".join(lines) if rows else "No open tasks"


def replace_config(path, contents):
    mode = path.stat().st_mode
    with NamedTemporaryFile("w", dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
        try:
            tmp.write(contents)
            os.fchmod(tmp.fileno(), mode)
            tmp.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def set_rofi_theme(light):
    config_home = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
    config = (config_home / "rofi/config.rasi").resolve()
    try:
        contents = config.read_text()
    except FileNotFoundError:
        return

    theme = "miko-light" if light else "miko"
    updated, count = re.subn(r'(^[ \t]*@theme[ \t]+"(?:[^"\n]*/)?)miko(?:-light)?(\.rasi")',
                             rf'\g<1>{theme}\2', contents, flags=re.MULTILINE)
    if not count:
        theme_file = config.parent / "themes" / f"{theme}.rasi"
        updated = f'{contents.rstrip()}\n\n@theme "{theme_file}"\n'
    if updated != contents:
        replace_config(config, updated)


def night_mode(toggle=False):
    style = CONFIG_DIR.parent / "style.css"
    if toggle:
        lock = os.open(style.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            flock(lock, LOCK_EX)
            light = 'light.css' not in style.read_text()
            theme = "light" if light else "dark"
            set_rofi_theme(light)
            replace_config(style, f'@import "style/{theme}.css";\n@import "style/base.css";\n')
        finally:
            os.close(lock)
    else:
        light = 'light.css' in style.read_text()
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

        tasks = action == "mikotask"
        paths = [TASK_DB, Path(str(TASK_DB) + "-wal")] if tasks else []

        def refresh():
            emit(TASK_ICON if tasks else CALENDAR_ICON,
                 task_tooltip() if tasks else "Calendar",
                 "active" if running else "inactive")

        watch_files(paths, refresh, app=(TASK_BUS if tasks else "local.mikocal.app", set_running))


if __name__ == "__main__":
    actions = {
        "open-calendar": lambda: launch("mikocal"), "toggle-mikotask": toggle_mikotask,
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
        else:
            actions[action]()
    except BrokenPipeError:
        sys.exit(0)
