#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: ~/scripts/install.sh [--dry-run] [--theme NAME] [--workstation | --dotfiles-only]
                           [--backups] [--kwallet-pam login|greetd]

By default install the Arch desktop, plugins and services, then use Vesper
on first setup or preserve the current palette on later runs.

  --dry-run        Print the plan and simulate Stow when available
  --workstation    Add AMD, ROCm, audio, gaming, development and personal apps
  --backups        Add pre-yay, rsync and Timeshift to either package profile
  --dotfiles-only  Only initialize Neovim, Stow, build Waybar and render themes
  --theme NAME     Select a palette from theme/.config/theme/palettes
  --kwallet-pam    Set up KWallet auto-unlock for TTY login (login) or greetd
  -h, --help       Show this help

For missing local projects, --workstation accepts SENTINEL_GIT_URL and
MOUSE_BATTERY_GIT_URL. MIKODOCTOR_GIT_URL requires MIKODOCTOR_REV (full commit).
Use SSH or a Git credential helper for private repos.
Existing checkouts stay at their current revisions.
EOF
}

die() { printf 'install.sh: %s\n' "$*" >&2; exit 1; }
run() {
    printf ' +'
    printf ' %q' "$@"
    printf '\n'
    # Background processes started by plugins must not inherit the lock.
    if ! $preview; then "$@" 9<&-; fi
}

preview=false
backups=false
profile=desktop
palette=
kwallet_pam=
while (( $# )); do
    case $1 in
        -h|--help) usage; exit 0 ;;
        --dry-run) preview=true ;;
        --backups) backups=true ;;
        --workstation|--dotfiles-only)
            [[ $profile == desktop ]] || die 'Choose one installation profile'
            profile=${1#--} ;;
        --theme)
            [[ ${2:-} =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]] || die 'Expected a palette name after --theme'
            palette=$2
            shift ;;
        --kwallet-pam)
            case ${2:-} in
                login|greetd) kwallet_pam=$2 ;;
                *) die 'Expected login or greetd after --kwallet-pam' ;;
            esac
            shift ;;
        *) die "Unknown option $1. See --help" ;;
    esac
    shift
done
[[ $profile != dotfiles-only || -z $kwallet_pam ]] ||
    die '--kwallet-pam requires package setup'
[[ $profile != dotfiles-only || $backups == false ]] ||
    die '--backups requires package setup'

# Keep optional repository locations out of package and build environments.
export -n SENTINEL_GIT_URL MOUSE_BATTERY_GIT_URL MIKODOCTOR_GIT_URL MIKODOCTOR_REV
if [[ $profile == workstation ]]; then
    for key in SENTINEL_GIT_URL MOUSE_BATTERY_GIT_URL MIKODOCTOR_GIT_URL; do
        url=${!key-}
        if [[ ${url,,} =~ ^https?://[^/]*@ ||
              $url =~ ://[^/]*:[^/]*@ || $url == *[?#]* ]]; then
            die "Use a plain Git URL for $key and authenticate through SSH or a Git credential helper."
        fi
    done
fi

(( EUID != 0 )) || die 'Run as your desktop user. The installer calls sudo when needed.'
scripts=$(dirname "$(realpath "${BASH_SOURCE[0]}")")
root=${scripts%/scripts}
[[ $root -ef $HOME/dotfiles ]] || die 'Clone the repository at ~/dotfiles for tmux and Yazi'
cd "$root"
[[ ${XDG_CONFIG_HOME:-$HOME/.config} == "$HOME/.config" &&
   ${XDG_DATA_HOME:-$HOME/.local/share} == "$HOME/.local/share" &&
   ${XDG_STATE_HOME:-$HOME/.local/state} == "$HOME/.local/state" ]] ||
    die 'This layout requires the default XDG config, data and state directories'
exec 9< .
lock=--exclusive
if $preview; then lock=--shared; fi
flock -n "$lock" 9 || die 'Another installation is running'

# Shared, non-executable inventory. Validate all rows before running anything.
desktop=() desktop_aur=() workstation=() workstation_aur=() multilib=()
modules=() backup_modules=() backup_packages=() project=() optional=()
system=() work_system=() user=()
declare -A seen=()
inventory=$scripts/install/inventory.tsv
[[ -f $inventory && ! -L $inventory ]] || die 'Missing installation inventory'
[[ $(stat -c %s -- "$inventory") -le 131072 && $(tail -c1 -- "$inventory" | wc -l) == 1 ]] ||
    die 'Expected a small, newline-terminated inventory'
while IFS= read -r row || [[ -n $row ]]; do
    group=${row%%$'\t'*}
    value=${row#*$'\t'}
    [[ $group != "$row" ]] || die 'Expected a tab-separated inventory'
    case $group in
        project) [[ $value =~ ^(go|rust)/[a-z0-9][a-z0-9-]{0,127}@[a-f0-9]{40}$ ]] || die 'Bad project pin' ;;
        optional) [[ $value =~ ^(sentinel|mouse-battery|mikodoctor)$ ]] || die 'Unknown private project' ;;
        desktop|desktop_aur|workstation|workstation_aur|multilib|backup_packages|modules|backup_modules|system|user|work_system)
            [[ $value =~ ^[a-z0-9][a-z0-9_+.-]{0,127}$ ]] || die 'Invalid inventory name' ;;
        *) die 'Unknown inventory group' ;;
    esac
    [[ ! -v seen[$row] ]] || die 'Duplicate inventory row'
    seen[$row]=1
    declare -n destination=$group
    destination+=("$value")
    unset -n destination
done < "$inventory"
for group in desktop desktop_aur workstation workstation_aur multilib backup_packages modules backup_modules system user work_system project optional; do
    declare -n destination=$group
    (( ${#destination[@]} )) || die "Missing inventory group $group"
    unset -n destination
done
system_units=("${system[@]}")
user_units=("${user[@]}")
if $backups; then modules+=("${backup_modules[@]}"); fi
stow_args=(-d "$root" -t "$HOME" "${modules[@]}")
script_args=(-d "$root" -t "$HOME/scripts" --ignore='^install$' scripts)
current=$HOME/.local/state/theme/current
if [[ -z $palette && ! -L $current && ! -e $current ]]; then palette=vesper; fi
if [[ -n $palette ]]; then
    [[ -f theme/.config/theme/palettes/$palette.toml ]] || die "Unknown palette $palette"
fi

# Theme hooks need regular files. The Waybar build writes into its module
# directory and Yazi resolves a relative link from its checkout.
for app in theme waybar yazi; do
    target=$HOME/.config/$app
    if [[ -e $target || -L $target ]]; then
        [[ $target -ef $root/$app/.config/$app ]] ||
            die "Move $target aside first so Stow can link the whole directory"
    fi
done
[[ ! -L $HOME/.local/share/nvim/site/pack ]] || die 'Neovim site/pack must be a real directory'
if command -v stow >/dev/null; then
    stow -nv "${stow_args[@]}"
    if [[ -d $HOME/scripts ]]; then stow -nv "${script_args[@]}"; fi
elif [[ $profile == dotfiles-only ]]; then
    die 'Install GNU Stow before using --dotfiles-only'
fi

install_yay() (
    build=$(mktemp -d)
    trap 'rm -rf -- "$build"' EXIT
    git clone https://aur.archlinux.org/yay.git "$build/yay"
    cd "$build/yay"
    makepkg -si --needed
)

install_packages() {
    [[ -f /etc/arch-release ]] || die 'The package and service setup requires Arch Linux'
    if [[ $profile == workstation ]]; then
        desktop+=("${workstation[@]}")
        desktop_aur+=("${workstation_aur[@]}")
        system_units+=("${work_system[@]}")
        if pacman-conf --repo-list | grep -Fxq multilib; then
            desktop+=("${multilib[@]}")
        else
            printf 'Skipping Steam and 32-bit drivers. Enable multilib and rerun to include them.\n'
        fi
    fi
    if $backups; then desktop+=("${backup_packages[@]}"); fi
    run sudo pacman -Syu --needed "${desktop[@]}"
    if ! command -v yay >/dev/null; then
        printf 'Build yay from https://aur.archlinux.org/yay.git with makepkg -si --needed\n'
        if ! $preview; then install_yay 9<&-; fi
    fi
    run yay -S --needed "${desktop_aur[@]}"
}

install_plugins() {
    local tpm=$HOME/.tmux/plugins/tpm
    if [[ ! -d $tpm ]]; then
        run git clone https://github.com/tmux-plugins/tpm.git "$tpm"
    fi
    run "$tpm/bin/install_plugins"
    run ya pkg install
}

configure_kwallet_pam() {
    local pam_file=/etc/pam.d/$kwallet_pam
    printf 'Configure KWallet auto-unlock in %s\n' "$pam_file"
    if ! $preview; then
        [[ -f $pam_file ]] || die "Missing $pam_file. Install the selected login service first."
        [[ -x /usr/bin/ksecretd && -f /usr/lib/security/pam_kwallet5.so ]] ||
            die 'KWallet PAM module or daemon is missing'
    fi
    run sudo python3 -I - "$pam_file" <<'PY'
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

path = Path(sys.argv[1])
original = path.lstat()
if not stat.S_ISREG(original.st_mode):
    sys.exit(f"Expected a regular PAM configuration file at {path}")

contents = path.read_text(encoding="utf-8")
rules = {
    "auth": "auth       optional     pam_kwallet5.so",
    "session": "session    optional     pam_kwallet5.so auto_start force_run kwalletd=/usr/bin/ksecretd",
}
for kind in tuple(rules):
    if re.search(rf"^\s*-?{kind}[ \t]+(?:\[[^\]\n]*\]|\S+)[ \t]+"
                 r"(?:\S*/)?pam_kwallet5\.so(?=[ \t\n]|$)", contents, re.M):
        del rules[kind]

if rules:
    updated = "\n".join([contents.rstrip("\n"), *rules.values(), ""])
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp_path = Path(temp.name)
        try:
            temp.write(updated.encode("utf-8"))
            temp.flush()
            os.fchown(temp.fileno(), original.st_uid, original.st_gid)
            os.fchmod(temp.fileno(), stat.S_IMODE(original.st_mode))
            os.fsync(temp.fileno())
            os.replace(temp_path, path)
        finally:
            temp_path.unlink(missing_ok=True)
PY
}

install_project() {
    local project=$1 url=$2 revision=${3:-}
    local dir=$HOME/dev/projects/$project name=${project##*/}
    local origin changes
    if [[ ! -e $dir && ! -L $dir ]]; then
        if [[ -z $url ]]; then
            printf 'Skipping %s (no local source or configured Git URL).\n' "$name"
            return
        fi
        run mkdir -p "${dir%/*}"
        if [[ $project == rust/mikodoctor ]]; then
            if [[ ! $revision =~ ^[a-f0-9]{40}$ || ! $url =~ ^(https://|ssh://|git@)[^[:space:]]+$ ]]; then
                printf 'Skipping MikoDoctor (provide a private Git URL and full revision).\n'
                return
            fi
            printf ' + git clone --revision %s -- <configured URL> %q\n' "$revision" "$dir"
            if ! $preview && ! git clone --revision "$revision" -- "$url" "$dir" 9<&- 2>/dev/null; then
                printf 'Skipping MikoDoctor (private source unavailable).\n'
                return
            fi
        elif [[ -n $revision ]]; then
            run git clone --revision "$revision" -- "$url" "$dir"
        else
            printf ' + git clone -- <configured URL> %q\n' "$dir"
            if ! $preview; then git clone -- "$url" "$dir" 9<&-; fi
        fi
    elif [[ $project == rust/mikodoctor && ( -L $dir || ! -d $dir/.git ) ]]; then
        printf 'Skipping MikoDoctor (expected a local Git checkout).\n'
        return
    elif [[ -e $dir/.git ]]; then
        if [[ -n $revision || ( $project == rust/mikodoctor && -n $url ) ]]; then
            origin=$(git -C "$dir" config --get remote.origin.url || true)
            origin=${origin/#git@github.com:/https://github.com/}
            url=${url/#git@github.com:/https://github.com/}
            if [[ ${origin%.git} != "${url%.git}" ]]; then
                printf 'Skipping %s (different Git remote).\n' "$dir" >&2
                return
            fi
            if [[ -n $revision && $(git -C "$dir" rev-parse HEAD) != "$revision" ]]; then
                printf 'Skipping %s (different revision).\n' "$dir" >&2
                return
            fi
        fi
        changes=$(git --no-optional-locks -C "$dir" status --porcelain)
        if [[ -n $changes ]]; then
            printf 'Skipping %s (local changes).\n' "$dir" >&2
            return
        fi
        printf 'Using existing checkout %s\n' "$dir"
    elif [[ -n $revision || ! -f $dir/Cargo.toml ]]; then
        printf 'Skipping existing path %s (unexpected project layout).\n' "$dir" >&2
        return
    fi

    local bin=$HOME/.local/bin/$name
    if [[ $project == go/mikoai ]]; then
        [[ ! -L $bin ]] || die "Existing symlink at $bin. Check it before installing MikoAI."
        run "$dir/install.sh"
        return
    fi

    run cargo build --release --locked --manifest-path "$dir/Cargo.toml" --target-dir "$dir/target" --bin "$name"
    local binary=$dir/target/release/$name
    # Older checkouts can use the standard binary link. Never run an ignored helper.
    if [[ $project == rust/mikodoctor && -f $dir/install-local.sh &&
          -x $dir/install-local.sh && ! -L $dir/install-local.sh ]] &&
        git -C "$dir" ls-files --error-unmatch -- install-local.sh &>/dev/null; then
        if ! run "$dir/install-local.sh"; then
            printf 'Skipping optional MikoDoctor integration. Review the local paths.\n' >&2
        fi
        return
    fi
    if [[ ! -e $bin && ! -L $bin ]]; then
        run ln -sT "$binary" "$bin"
    elif [[ ! $bin -ef $binary ]]; then
        printf 'Keeping existing %s. Build available at %s.\n' "$bin" "$binary"
    fi
}

if [[ $profile != dotfiles-only ]]; then install_packages; fi
run git submodule update --init --recursive
run mkdir -p "$HOME/scripts" "$HOME"/.config/{hypr,opencode} "$HOME"/.local/{bin,share/nvim/site/pack} \
    "$HOME"/Pictures/{Screenshots,wallpapers}
run stow -v "${script_args[@]}"
run stow -v "${stow_args[@]}"
if $backups; then
    printf 'Before using pre-yay, verify ~/.config/pre-yay/mounts and Timeshift. See %s/README.md.\n' "$root"
fi

theme=$HOME/.local/bin/theme
run "$theme" build
run make -B -C "$HOME/.config/waybar"
if [[ -n $palette ]]; then run "$theme" "$palette"; fi
run "$theme" check
run "$theme" current

if [[ $profile != dotfiles-only ]]; then
    run sudo systemctl enable "${system_units[@]}"
    # Write the login-time links even when there is no user bus yet.
    run systemctl --user --root=/ enable "${user_units[@]}"
    if [[ $profile == workstation ]]; then
        for pin in "${project[@]}"; do
            path=${pin%@*}
            install_project "$path" "https://github.com/mikothedog/${path##*/}.git" "${pin#*@}"
        done
        for app in "${optional[@]}"; do
            case $app in
                sentinel) install_project rust/sentinel "${SENTINEL_GIT_URL:-}" ;;
                mouse-battery) install_project rust/mouse-battery "${MOUSE_BATTERY_GIT_URL:-}" ;;
                mikodoctor) install_project rust/mikodoctor "${MIKODOCTOR_GIT_URL:-}" "${MIKODOCTOR_REV:-}" ;;
            esac
        done
    fi
    install_plugins
    if [[ -n $kwallet_pam ]]; then configure_kwallet_pam; fi
fi
if $preview; then
    printf 'Preview complete. No changes made.\n'
elif [[ $profile != dotfiles-only ]]; then
    printf 'Desktop installed. Reboot to activate services and run start-hyprland from a TTY.\n'
fi
