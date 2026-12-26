# Theme reload hooks

The switcher runs executable regular files from this directory in name order. Each
receives the absolute path to `theme/current` and a reason (`switch`, `build`, or
`reload`). Hooks run under the switch lock, with the lock descriptor closed in
each hook. A hook has five seconds to finish. Failures are reported individually.

Hooks should check that the application is already running and use its supported
live refresh mechanism. Skip unavailable tools and unconfigured consumers.
Keep Ghostty, Hyprland, Waybar, tmux, and Neovim IPC hooks for their integration
phases, where the live reload mechanism and session ownership can be verified.
The Neovim package listens for the `User ThemeReload` event.

Templates are discovered recursively under `templates/` and rendered to the
same relative path without the `.tmpl` suffix. Use `{{ table.key | hex }}` for a
color and numeric keys such as `ansi.normal.0` for ANSI slots. Prefix a line
with `{{? table.key }}` to omit it when that palette has no such optional role.
