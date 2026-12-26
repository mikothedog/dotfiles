# Blueprint Waybar

From ~/dotfiles run `stow waybar`, then `make -B -C ~/.config/waybar` after checkout or relocation. The build needs GTK 3, GIO Unix, JSON-GLib development files, pkg-config and a C compiler. It builds the window module and writes its absolute library path.

Run `waybar` for Blueprint. Active modules are inline in `config.jsonc`. Helpers live in `scripts/`. The build links `theme.css` to the selected palette. The compact clock flag lives in `$XDG_STATE_HOME/waybar/compact-clock` (default `~/.local/state/waybar/compact-clock`).

The live helpers require Python 3, PyGObject (`python-gobject` on Arch), a session bus, Hyprland with Lua dispatch, and iproute2. The optional mikocal, mikotask and mikocodex executables are looked up on PATH first, then under `~/dev/projects/rust/<name>/target/release/`. Missing programs disable the corresponding launch actions. MikoCal and MikoTask watch their respective GTK session names. Click the list icon to toggle MikoTask. Hover to preview up to five open tasks, earliest due first. The clock rebuilds its agenda at minute boundaries and when its display mode changes. MikoCodex needs `codex` on PATH. It shows cached quota immediately and refreshes on startup and every four minutes. Click to toggle the drawer. The module stays highlighted while the window is open.

Left-click the palette icon to cycle through built themes in alphabetical order. Right-click to choose one in Rofi. Hover to see the current theme. Run `theme build` after adding a palette.

Reload Waybar after changing helper code so the long-running processes use it.
