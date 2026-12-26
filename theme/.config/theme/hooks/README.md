# Theme reload hooks

The switcher runs executable regular files from this directory in name order. Each
receives the absolute path to `theme/current` and a reason (`switch`, `build`, or
`reload`). Hooks run under the switch lock, with the lock descriptor closed in
each hook. A hook has five seconds to finish. Failures are reported individually.

Hooks should check that the application is already running and use its supported
live refresh mechanism. Skip unavailable tools and unconfigured consumers.
Ghostty reloads through the session bus owner's SIGUSR2 handler. Waybar reloads
on SIGUSR2 and reads the stylesheet for the newly selected palette.
The Hyprland hook requests a config reload over IPC. Its launch commands run
at compositor startup. The tmux hook sources the generated color fragment and
the handwritten status layout with the existing server.

The Neovim site bootstrap runs under lazy.nvim and loads the standalone
package. Each participating instance opens a socket in the private
`miko-theme-nvim` runtime directory and listens for `User ThemeReload`. In an
editor opened before deployment, run
`:execute 'source ' . fnameescape(stdpath('data') . '/site/plugin/theme-bootstrap.lua')`
once to activate it in place.

Templates are discovered recursively under `templates/` and rendered to the
same relative path without the `.tmpl` suffix. Use `{{ table.key | hex }}` for a
color and numeric keys such as `ansi.normal.0` for ANSI slots. Prefix a line
with `{{? table.key }}` to omit it when that palette has no such optional role.

Fastfetch's handwritten config uses JSON syntax and the original dark label
colors. The build substitutes those colors using each palette's `fastfetch`
table. The installed launcher uses the generated config unless given an explicit
`--config`.

The theme hook sends a reload datagram to listening Unix sockets in
`$XDG_RUNTIME_DIR/theme`. Clients can read the new palette from
`theme/current/theme/colors.json` under the state directory. Mako reloads
over D-Bus. The desktop hook updates the GNOME color-scheme preference.
