# Arch Linux desktop dotfiles

<img src="shared-assets/.config/assets/logo.png" alt="Fastfetch logo" width="160">

GNU Stow packages for a Hyprland Lua desktop. Keep the checkout at `~/dotfiles`
and use the default XDG directories for the tmux layout, theme links and hooks.

## Install on Arch Linux

Start from a booted Arch installation with a working connection, Git and sudo.
The base system, kernel and bootloader are prerequisites. Run these commands
as your regular desktop user.

```bash
git clone https://github.com/mikothedog/dotfiles.git ~/dotfiles
~/dotfiles/scripts/install.sh --dry-run
~/dotfiles/scripts/install.sh
```

The installer runs a full Pacman upgrade, builds yay if missing and installs
the [desktop packages](scripts/install/inventory.tsv) including Waybar from the AUR.
Review the package prompts as they appear. It initializes the Neovim submodule,
stows the modules below, renders and checks every palette, compiles the three
Waybar modules and installs tmux and Yazi plugins. The first run selects Vesper.
Reruns keep the active palette unless you pass `--theme NAME`.

The installer enables Bluetooth, time sync, SSD trimming, package cache cleanup,
PipeWire, WirePlumber and Mako. Reboot to activate the services, then run
`start-hyprland` from a TTY.

Use `~/dotfiles/scripts/install.sh --workstation` for the full AMD workstation, including ROCm,
Ollama and its service, Scarlett and guitar tools, Android and development tools.
Enable `[multilib]` in Pacman first to include Steam and 32-bit Radeon drivers.
Both profiles use current Arch and AUR releases. Review the package lists when
restoring on different hardware.
Add [`--backups`](#pre-update-backups) to either profile to install the optional
backup tools. Neither profile requires a backup drive.

For the configured shell and `~/.local/bin` on PATH, run `chsh -s /usr/bin/zsh`
and log in again. Stow links the installer into `~/scripts`. Its package list
and Git sources stay in `~/dotfiles/scripts/install/`.

```bash
~/scripts/install.sh --dry-run --workstation
~/scripts/install.sh --dry-run --workstation --backups
~/scripts/install.sh --dotfiles-only          # skip packages, services and plugins
~/scripts/install.sh --dotfiles-only --theme retrobox
```

Move conflicting files outside the checkout and rerun. Stow checks for conflicts
before linking. Keep `~/.config/theme`, `~/.config/waybar` and `~/.config/yazi` as
whole-directory links. See [Personalize](#personalize) for wallpapers and local apps.

### Personal apps

`--workstation` clones missing projects at the [recorded commits](scripts/install/inventory.tsv)
using Git's detached checkout mode. It builds MikoCal, MikoTask and MikoCodex
under `~/dev/projects/rust` with `cargo build --release --locked` and links the
release binaries into `~/.local/bin`. Existing Rust commands take precedence.
MikoAI uses its own installer in `~/dev/projects/go/mikoai` to build the Go
binary and install its desktop entry and icon.

Keep Sentinel and mouse-battery under `~/dev/projects/rust`. To clone either
missing project, set `SENTINEL_GIT_URL` or `MOUSE_BATTERY_GIT_URL` before
running the installer. Each is skipped when both its directory and URL are
absent. Use SSH or a Git credential helper for private repositories. Keep
credentials out of clone URLs and the public manifest. The installer clones
projects under `~/dev/projects`, outside the dotfiles checkout.

The installer skips modified checkouts, conflicting remotes and revisions that
differ from the recorded commit. To upgrade a pinned app, update its checkout
and the matching commit in `scripts/install/inventory.tsv` together.

## Packages

| Package | Contents |
| --- | --- |
| fastfetch | System summary and a palette-aware launcher |
| ghostty | Terminal configuration and color presets |
| hyprland | Compositor, Hypridle, Hyprlock, Hyprpaper, shortcuts and toggle-mute |
| mako | Notifications |
| nvim | [Neovim configuration](https://github.com/mikothedog/nvim-config) submodule |
| opencode | Local Ollama provider and system TUI theme |
| pre-yay | Optional with `--backups`. Samsung T7 home mirror and Timeshift snapshot helper |
| rofi | Application launcher and avatar menu |
| scripts | Installer linked into `~/scripts` |
| shared-assets | Fastfetch logo, lock screen image and animated Waybar avatar |
| spotify-launcher | Spotify launcher options |
| starship | Prompt layout and fallback colors |
| theme | Palette sources, renderer, reload hooks, CLI and Neovim site plugin |
| tmux | Terminal multiplexer configuration and status layout |
| waybar | Panel with native active-window and avatar modules |
| yazi | File manager settings, keymaps and plugin manifest |
| zsh | Environment, PATH and interactive shell |

### Pre-update backups

`--backups` adds rsync, Timeshift and the `~/.local/bin/pre-yay` Stow link
to the desktop or workstation install. It cannot be combined with
`--dotfiles-only`. The installer never runs a backup, mounts a drive or
writes your private settings. Omitting the flag leaves existing backups,
packages and links alone.

For a workstation installation with backups, run

```bash
~/dotfiles/scripts/install.sh --workstation --backups
```

To link only the helper on an existing system with its dependencies installed,
run `stow -d "$HOME/dotfiles" -t "$HOME" pre-yay` with `~/.local/bin` present.

The helper is specific to the owner of `/home/miko`. For a new setup, copy
the [example](scripts/install/pre-yay.example) outside Git without replacing
existing settings.

```bash
mkdir -p -m 700 ~/.config/pre-yay
(umask 077 && set -C && cat ~/dotfiles/scripts/install/pre-yay.example > ~/.config/pre-yay/mounts)
```

Edit `~/.config/pre-yay/mounts` (mode 600). Replace all three placeholders
with the following values, one per line with no quotes or comments.

1. Root filesystem UUID from `findmnt -nro UUID --mountpoint /`.
2. Boot filesystem UUID from `findmnt -nro UUID --mountpoint /boot`.
3. Verified NVMe partition path for Timeshift, as shown by `lsblk -f`.

Configure Timeshift first. After a reinstall, restore any missing home files
from the T7 **before** running `pre-yay`. The helper checks both filesystem
UUIDs before mounting the backup drive. Verify the external disk label
`T7_HOME` and the destination `/mnt/t7-home/miko-home/`. **rsync --delete
mirrors deletions** and skips `.cache`, `target` and `node_modules` directories.
Timeshift runs afterward and the script retains the ten newest listed snapshots.

After a successful copy and any requested unmount, the helper prints confirmation
and atomically records an ISO 8601 timestamp in
`${XDG_STATE_HOME:-$HOME/.local/state}/pre-yay/t7-home.last-success`.
Copy or unmount failure leaves the previous timestamp intact. A later Timeshift
failure still exits with an error but preserves the new home-copy timestamp.

## Manual requirements

Install Git, GNU Stow, Bash, coreutils, util-linux, procps-ng and Python 3.11
or newer. Use Hyprland with Lua configuration support (0.55+), hypridle,
hyprlock, hyprpaper, Ghostty, Mako, Rofi and Waybar with CFFI support.
Install the applications for the packages you select, JetBrains Mono and a
Nerd Font for icons.

Waybar needs make, a C compiler, pkgconf, gtk3, glib2, json-glib,
python-gobject, iproute2 and a session bus. Zsh uses starship, zoxide and
zsh-autosuggestions. Desktop bindings use wl-clipboard, cliphist, grim,
slurp, libnotify, wireplumber, playerctl and rofi-emoji.
Review [the bindings](hyprland/.config/hypr/conf/keybinds.lua) for optional apps.

## Manual install

Run in Bash. Back up conflicting files outside the checkout before deployment.
Create real parent directories so Stow can share them with local app state.
Keep the theme configuration directory folded so the renderer sees regular
palette files and executable hooks.

```bash
git clone --recurse-submodules https://github.com/mikothedog/dotfiles.git ~/dotfiles
cd ~/dotfiles
mkdir -p ~/scripts ~/.config/{hypr,opencode} ~/.local/bin ~/.local/share/nvim/site/pack
stow -nv -d "$PWD" -t "$HOME/scripts" --ignore='^install$' scripts
packages=(fastfetch ghostty hyprland mako nvim opencode rofi shared-assets spotify-launcher starship theme tmux waybar yazi zsh)
stow -nv -d "$PWD" -t "$HOME" "${packages[@]}"
```

Resolve conflicts shown in the preview, then continue in the same shell.

```bash
stow -v -d "$PWD" -t "$HOME/scripts" --ignore='^install$' scripts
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
- Supply `~/Pictures/wallpapers/pixel-view.png` for Hyprpaper and Hyprlock and
  `~/Pictures/wallpapers/februus.png` for Hyprpaper's preload or edit those paths.
  Create `~/Pictures/Screenshots` for the screenshot shortcut.
- **Super+A** toggles MikoAI, which uses Ollama. OpenCode expects a local Ollama service
  with the models listed in its config. The battery shortcut uses mouse-battery.

## Waybar

The guitarist immediately left of the window title watches Scarlett Solo 4th Gen
input 1 through shared PipeWire capture. The HiFi profile calls this source
`Mic1`. Enable INST on the Scarlett to show the idle guitarist and start
capture. A peak above threshold animates the icon until 40 ms after
the last note. Line mode or USB removal hides it and releases capture.
INST is a manual switch. A cable change alone does not affect visibility.

Rebuild with `make -C ~/.config/waybar` and reload with `pkill -USR2 -x waybar`.
Tune `custom/guitar` in `config.jsonc` with `--threshold -45` (peak dBFS),
`--hold-ms 40` or `--device` followed by the exact source name from
`wpctl status -n`. The playing animation uses a transparent strip matching
the GIF so GTK can advance frames without calling the detector.

Check `ps -C waybar-guitar -o pid,etime,pcpu,rss` after a minute of silence.
Strum to check the quick stop, then unplug and reconnect the interface
to check that the icon follows INST mode. Only one bar owns capture.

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

The launchers look for `mikocal`, `mikotask`, `mikocodex` and `sentinel` on `PATH`, then in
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

### Optional MikoDoctor

Workstation setup accepts a clean local Git checkout at
`~/dev/projects/rust/mikodoctor` or a separately supplied `MIKODOCTOR_GIT_URL`
and full `MIKODOCTOR_REV` for a fresh clone. Keep both outside this repository.
Use SSH or a credential helper. Without access the installer skips the app.
The avatar menu opens the user-local binary. No timer is enabled.

The installer reads one group and one value per line in the tab-separated
inventory. Public project values use `language/name@commit`. Keep optional
sources, mount settings, personal images and credentials outside this file.
