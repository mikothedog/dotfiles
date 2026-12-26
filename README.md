<p align="center">
  <img src="shared-assets/.config/assets/logo.png" alt="Bla"/>
</p>

## Installation

Initialize Neovim and preview the explicit package list in Bash.

```bash
cd ~/dotfiles
git submodule update --init --recursive
packages=(fastfetch ghostty hyprland mako nvim opencode rofi shared-assets spotify-launcher starship theme tmux waybar yazi zsh)
stow -n -v -d "$PWD" -t "$HOME" "${packages[@]}"
```

After reviewing the preview, deploy from the same shell.

```bash
stow -v -d "$PWD" -t "$HOME" "${packages[@]}"
```

For one package use `stow -v -d "$PWD" -t "$HOME" waybar`.
Always name packages explicitly to avoid creating package links in your home directory.

Build and select the initial palette before launching the themed apps.

```bash
~/.local/bin/theme build
~/.local/bin/theme miko
```

Theme switches refresh Hyprland, tmux, and participating Neovim editors in place.
Hyprlock and Fastfetch read the selected palette on their next invocation.
Yazi uses terminal defaults and OpenCode uses its terminal-derived `system`
theme.

New Zsh shells use the generated Starship config when available. To update
`STARSHIP_CONFIG` in an existing shell after the first successful build, run
`export STARSHIP_CONFIG="${XDG_STATE_HOME:-$HOME/.local/state}/theme/current/starship/starship.toml"`.
