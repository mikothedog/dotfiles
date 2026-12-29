"""Provide memory, battery and system-control modules for Waybar."""

from html import escape
from contextlib import closing
import heapq
import json
import os
from pathlib import Path
import sqlite3
import shutil
import subprocess
import sys
import time


THEME = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "theme/current"
POWER_SUPPLIES = Path("/sys/class/power_supply")
CALENDAR_ICON = "󰸗"  # calendar-month
TASK_ICON = "󰉹"  # format-list-bulleted
TASK_DB = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") / "mikotask/tasks.db"
TASK_BUS = "local.mikotask.app"
THEME_ICON = "󰏘"  # palette
THEME_CLI = Path.home() / ".local/bin/theme"


def emit(text, tooltip="", state="", *, alt=None):
    payload = {"text": text, "tooltip": tooltip, "class": state}
    if alt is not None:
        payload["alt"] = alt
    print(json.dumps(payload), flush=True)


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
        emit("MEM —", "Memory information unavailable", "unavailable", alt="MEM —")
        return
    consumers = []
    for kib, name in heapq.nlargest(3, resident_processes()):
        size = gib(kib) if kib >= 1024**2 else f"{kib / 1024:.1f} MiB"
        consumers.append(f"{escape(name)} · {size}")
    tooltip = "Largest resident memory consumers\n" + "\n".join(consumers)
    used_label = gib(used)
    total_label = gib(total, compact=True)
    emit(f"MEM {used_label} / {total_label}", tooltip,
         alt=f"MEM {used / total:.0%}\n{used_label}/{total_label}")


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
    app = shutil.which(name) or Path.home() / "dev/projects/rust" / name / "target/release" / name
    if not os.access(app, os.X_OK):
        return
    # Keep the app alive when Waybar reloads and terminates its click process group.
    subprocess.Popen([app], start_new_session=True)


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


def active_theme():
    try:
        return THEME.readlink().name
    except OSError:
        return ""


def show_theme():
    name = escape(active_theme()) or "None"
    emit(THEME_ICON, f"Theme: <b>{name}</b>\nLeft click: Next theme\nRight click: Choose theme")


def switch_theme(pick=False):
    listing = subprocess.check_output([THEME_CLI, "list"], text=True)
    names = [line.removesuffix(" (active)") for line in listing.splitlines()
             if " " not in line or line.endswith(" (active)")]
    names.sort()
    if not names:
        return
    active = active_theme()
    index = names.index(active) if active in names else -1
    if pick:
        result = subprocess.run(
            ["rofi", "-dmenu", "-p", "Theme", "-no-custom", "-selected-row", str(max(index, 0))],
            input="\n".join(names) + "\n", text=True, stdout=subprocess.PIPE)
        name = result.stdout.strip()
        if result.returncode or name not in names:
            return
    else:
        name = names[(index + 1) % len(names)]
    os.execl(THEME_CLI, str(THEME_CLI), name)


def watch_button(action):
    from watch import watch_files
    if action == "theme":
        watch_files([], show_theme, follow_link=THEME)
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
        "toggle-mikotask": toggle_mikotask,
        "memory": memory, "battery": battery,
        "theme": show_theme, "next-theme": switch_theme,
        "pick-theme": lambda: switch_theme(pick=True),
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
