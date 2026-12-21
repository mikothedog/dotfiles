"""File and session-bus events for persistent Waybar helpers."""

from gi.repository import Gio, GLib


def watch_files(paths, refresh, *, minute=False, app=None):
    loop = GLib.MainLoop()
    monitors = []
    pending = False

    def update():
        nonlocal pending
        pending = False
        try:
            refresh()
        except BrokenPipeError:
            loop.quit()
        return False

    def schedule(*args):
        nonlocal pending
        if not pending:
            pending = True
            GLib.idle_add(update)

    def changed(monitor, file, other, event):
        if any(f and f.get_path() in names for f in (file, other)):
            schedule()

    def tick():
        schedule()
        GLib.timeout_add(60001 - GLib.get_real_time() // 1000 % 60000, tick)
        return False

    names = {str(path.resolve()) for path in paths}
    for directory in {path.resolve().parent for path in paths}:
        monitor = Gio.File.new_for_path(str(directory)).monitor_directory(
            Gio.FileMonitorFlags.WATCH_MOVES, None)
        monitor.set_rate_limit(10)
        monitor.connect("changed", changed)
        monitors.append(monitor)
    if app:
        name, state = app

        def owner_changed(conn, name, owner=None):
            state(bool(owner))
            schedule()

        Gio.bus_watch_name(Gio.BusType.SESSION, name, Gio.BusNameWatcherFlags.NONE,
                           owner_changed, owner_changed)
    if minute:
        tick()
    elif not app:
        schedule()
    loop.run()
