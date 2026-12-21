# Blueprint Waybar

From ~/dotfiles run `stow waybar`, then `make -B -C ~/.config/waybar` after checkout or relocation. The build needs GTK 3, GIO Unix, JSON-GLib development files, pkg-config and a C compiler. It builds the window module and writes its absolute library path.

Run `waybar` for Blueprint. The original files are preserved in `backup/`. The modules and shell script links support the original config and Hyprland shortcuts.

The live helpers require Python 3, PyGObject (`python-gobject` on Arch), a session bus, Hyprland with Lua dispatch, and iproute2. Mikocal indicators watch the session name `local.mikocal.app`. The clock rebuilds its agenda at minute boundaries and on clock or theme changes. MikoCodex uses the release build at `~/dev/projects/rust/mikocodex/target/release/mikocodex` and needs `codex` on PATH. It shows cached quota immediately and refreshes on startup and every four minutes. Click to toggle the drawer. The module stays highlighted while the window is open.

Reload Waybar after changing helper code so the long-running processes use it.
