# Package inputs for install.sh. Keep build dependencies explicit.
desktop=(
    base-devel linux-api-headers git stow pacman-contrib python lua glib2 gtk3 json-glib
    python-gobject pkgconf iproute2 xdg-user-dirs xdg-utils
    hyprland hypridle hyprlock hyprpaper xdg-desktop-portal-hyprland
    xorg-xwayland mesa polkit-kde-agent kwallet-pam qt5-wayland qt6-wayland
    ghostty mako rofi rofi-emoji cliphist wl-clipboard grim slurp libnotify
    bluez bluetui impala wireplumber pipewire libpipewire pipewire-pulse pipewire-alsa
    pipewire-jack gst-plugin-pipewire libpulse playerctl pavucontrol
    ttf-jetbrains-mono ttf-jetbrains-mono-nerd ttf-liberation otf-font-awesome
    noto-fonts noto-fonts-emoji noto-fonts-cjk noto-fonts-extra
    fastfetch zsh zsh-autosuggestions zsh-syntax-highlighting starship zoxide
    tmux neovim tree-sitter-cli ripgrep fzf yazi nsxiv mpv spotify-launcher
    btop 7zip wget man-db man-pages openssh
)
desktop_aur=(waybar-git zen-browser-bin opencode-bin ttf-vt323)

workstation=(
    amd-ucode linux-firmware amdgpu_top mesa-utils vulkan-radeon
    xf86-video-amdgpu xf86-video-ati xorg-server xorg-xinit
    ollama-rocm rocm-smi-lib openai-codex
    alsa-scarlett-gui yabridgectl
    android-tools scrcpy jdk-openjdk jdk21-openjdk nodejs npm rust go cmake meson
    gtk4 sqlite tzdata libxkbcommon wayland zenity webkit2gtk-4.1 webkitgtk-6.0
    discord glow greetd-tuigreet htop nano tree usbutils smartmontools
    zram-generator woff2-font-awesome wofi
)
workstation_aur=(
    android-sdk-cmdline-tools-latest downgrade localsend-bin
    scarlett2-firmware tone3000-plugin-bin
)
multilib=(steam lib32-mesa lib32-vulkan-radeon)
backup_packages=(rsync timeshift)
