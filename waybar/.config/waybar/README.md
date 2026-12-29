# Blueprint Waybar

Click the spinning avatar at the far right for MikoCal, MikoTask and Theme
Switcher. In Hyprland, press **Super+O** to toggle a compact Rofi menu
with the same choices below the avatar. Use the arrow keys and Enter to select or Escape to
dismiss. Theme Switcher opens the Rofi theme picker.

## Installation

From ~/dotfiles run `stow waybar`, then `make -B -C ~/.config/waybar` after checkout or relocation. The build needs GTK 3, GIO Unix, JSON-GLib development files, pkg-config and a C compiler. It builds both modules and writes their absolute library paths. The avatar uses `~/.config/assets/avatar-spin.gif` from the shared-assets Stow package.

Run `waybar` for Blueprint. Active modules are inline in `config.jsonc`. Helpers live in `scripts/`. The build links `theme.css` to the selected palette. The compact clock flag lives in `$XDG_STATE_HOME/waybar/compact-clock` (default `~/.local/state/waybar/compact-clock`).

The live helpers require Python 3, PyGObject (`python-gobject` on Arch), a session bus, Hyprland with Lua dispatch, and iproute2. The optional mikocal, mikotask and mikocodex executables are looked up on PATH first, then under `~/dev/projects/rust/<name>/target/release/`. Missing programs disable the corresponding launch actions. The clock rebuilds its agenda at minute boundaries and when its display mode changes. MikoCodex needs `codex` on PATH. It shows cached quota immediately and refreshes on startup and every four minutes. Click to toggle the drawer. The module stays highlighted while the window is open.

Run `theme build` after adding a palette.

Reload Waybar after changing helper code so the long-running processes use it.
