# Arch Linux desktop dotfiles

<img src="shared-assets/.config/assets/logo.png" alt="Fastfetch logo" width="160">

GNU Stow packages for a Hyprland Lua desktop. The setup below selects **Vesper**
and uses the default XDG directories under your home directory. Keep the checkout
at `~/dotfiles` for the tmux layout and reload hooks.

## Packages

| Package | Contents |
| --- | --- |
| fastfetch | System summary and a palette-aware launcher |
| ghostty | Terminal configuration and color presets |
| hyprland | Compositor, Hypridle, Hyprlock, Hyprpaper, shortcuts and toggle-mute |
| mako | Notifications |
| nvim | [Neovim configuration](https://github.com/mikothedog/nvim-config) submodule |
| opencode | Local Ollama provider and system TUI theme |
| rofi | Application launcher and avatar menu |
| shared-assets | Fastfetch logo, lock screen image and animated Waybar avatar |
| spotify-launcher | Spotify launcher options |
| starship | Prompt layout and fallback colors |
| theme | Palette sources, renderer, reload hooks, CLI and Neovim site plugin |
| tmux | Terminal multiplexer configuration and status layout |
| waybar | Panel with native active-window and avatar modules |
| yazi | File manager settings, keymaps and plugin manifest |
| zsh | Environment, PATH and interactive shell |

## Requirements

Install Git, GNU Stow, Bash, coreutils, util-linux, procps-ng and Python 3.11
or newer. Use Hyprland with Lua configuration support (0.55+), hypridle,
hyprlock, hyprpaper, Ghostty, Mako, Rofi and Waybar with CFFI support.
Install the applications for the packages you select, JetBrains Mono and a
Nerd Font for icons.

Waybar needs make, a C compiler, pkgconf, gtk3, glib2, json-glib,
python-gobject, iproute2 and a session bus. Zsh uses starship, zoxide and
zsh-autosuggestions. Desktop bindings use wl-clipboard, cliphist, grim,
slurp, libnotify, wireplumber, playerctl, brightnessctl and rofi-emoji.
Review [the bindings](hyprland/.config/hypr/conf/keybinds.lua) for optional apps.

## Install

Run in Bash. Back up conflicting files outside the checkout before deployment.
Create real parent directories so Stow can share them with local app state.
Keep the theme configuration directory folded so the renderer sees regular
palette files and executable hooks.

```bash
git clone --recurse-submodules https://github.com/mikothedog/dotfiles.git ~/dotfiles
cd ~/dotfiles
mkdir -p ~/.config/{hypr,opencode} ~/.local/bin ~/.local/share/nvim/site/pack
packages=(fastfetch ghostty hyprland mako nvim opencode rofi shared-assets spotify-launcher starship theme tmux waybar yazi zsh)
stow -nv -d "$PWD" -t "$HOME" "${packages[@]}"
```

Resolve conflicts shown in the preview, then continue in the same shell.

```bash
stow -v -d "$PWD" -t "$HOME" "${packages[@]}"
~/.local/bin/theme build
make -B -C ~/.config/waybar
~/.local/bin/theme vesper
~/.local/bin/theme check
```

Start a new Zsh shell to pick up the generated Starship config. For an existing
checkout initialize Neovim with `git submodule update --init --recursive`.
Neovim 0.13 installs plugins from its lockfile with `vim.pack`. Keep
`site/pack` a real directory so installed plugins stay outside the theme
package. Install TPM in
`~/.tmux/plugins/tpm` and press Ctrl-a then Shift-I in tmux. Run
`ya pkg install` for Yazi's plugins.

## Personalize

- Adjust `~/.config/hypr/conf/monitors.lua` (HDMI-A-2 at 4K 120 Hz with an
  automatic fallback) and `conf/input.lua` (US and Hebrew layouts).
- Supply `~/Pictures/wallpapers/februus.png` for Hyprpaper and
  `~/Pictures/wallpapers/gruvbox_girl.png` for Hyprlock or edit those paths.
  Create `~/Pictures/Screenshots` for the screenshot shortcut.
- **Super+A** toggles MikoAI, which uses Ollama. OpenCode expects a local Ollama service
  with the models listed in its config. The battery shortcut uses mouse-battery.

## Waybar

Click the spinning avatar at the far right or press **Super+O** to toggle
the same Rofi menu. Choose MikoCal, MikoTask, MikoCodex, Sentinel,
MikoAI or Theme Switcher.
Hover to highlight and click once to launch. You can also use the arrow keys
and Enter, or press Escape to dismiss the menu.

Edit [avatar.tsv](waybar/.config/waybar/menus/avatar.tsv) to add or reorder
entries. Each row contains a label, an executable and optional arguments
separated by literal tabs. Relative paths resolve under `$XDG_CONFIG_HOME`
(default `~/.config`). Bare commands use `PATH`. For shell logic, use a script.
Blank lines and lines starting with `#` are skipped.

Run `~/.config/rofi/scripts/compact-menu.sh path/to/menu.tsv` to reuse the
launcher. Give each menu a distinct filename for independent toggling.
The row count is automatic. Edit [compact-menu.rasi](rofi/.config/rofi/themes/compact-menu.rasi)
to change the layout.

The launchers look for `mikocal`, `mikotask` and `mikocodex` on `PATH`, then in
`~/dev/projects/rust/<name>/target/release/`. MikoCodex also uses the `codex` CLI.
While a local Codex turn is running, a spinning avatar replaces `CX` next to
the remaining quota. Click the module to toggle the MikoCodex drawer.
Click the clock to toggle its compact display.

Waybar reads `config.jsonc` and uses helpers in `scripts/`. The build compiles
the native modules, writes their absolute paths and links the current theme.
Rebuild after moving the checkout or editing native code. Press **Super+Shift+R**
to restart Waybar.

## Themes

Run `theme list`, `theme current` or `theme vesper`. Run `theme build` after
changing palettes, templates, Fastfetch or Starship. Use `theme check` to
detect stale outputs and `theme reload` to retry the hooks. Only paired
palettes support `theme toggle` (miko and miko-light). **`theme delete NAME`
deletes the inactive source file in this checkout and edits its toggle partner.**

Generated files live under `~/.local/state/theme/current`. Ghostty, Mako and
Rofi expect this default layout. Switching refreshes running Ghostty, Mako,
Waybar, Hyprland, tmux and participating Neovim instances and updates the
desktop color preference. Hyprlock, Rofi and Fastfetch read colors on launch.
Yazi reads the active palette on launch through its stowed `theme.toml` symlink.
The link expects the default state layout and the checkout at `~/dotfiles`.
An open Yazi can reload its theme with `app:theme` or by reopening it.
OpenCode uses its system theme.

Executable files in `theme/.config/theme/hooks/` run in name order with the
absolute path to the current theme and a reason (`switch`, `build` or `reload`).
Each hook has five seconds to finish. Skip applications that are not running.
Neovim listens for `User ThemeReload`. Other clients can listen on Unix sockets
under `$XDG_RUNTIME_DIR/theme` and read `theme/current/theme/colors.json` in the
state directory.

Templates render to their relative paths without the `.tmpl` suffix. Use
`{{ table.key | hex }}` for colors, numeric keys such as `ansi.normal.0` for
ANSI slots and a leading `{{? table.key }}` to omit a line for a missing role.

## Update and troubleshoot

From the checkout, run `git pull --ff-only` and `git submodule update --init --recursive`.
Preview changes with `stow -nRv -t "$HOME" waybar`, apply with
`stow -Rv -t "$HOME" waybar` or remove links with `stow -Dv -t "$HOME" waybar`.
Substitute another package as needed. For missing colors run `theme build`, select a palette,
then check `theme check` and `hyprctl configerrors`.
