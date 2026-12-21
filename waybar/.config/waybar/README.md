# Blueprint Waybar

From ~/dotfiles run `stow waybar`, then `make -B -C ~/.config/waybar` after checkout or relocation. The build needs GTK 3, GIO Unix, JSON-GLib development files, pkg-config and a C compiler. It builds the window module and writes its absolute library path.

Run `waybar` for Blueprint. The original files are preserved in `backup/`. The modules and shell script links support the original config and Hyprland shortcuts.
