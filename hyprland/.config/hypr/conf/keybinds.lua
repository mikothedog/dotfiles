-- See https://wiki.hypr.land/Configuring/Basics/Binds/

local terminal = "ghostty +new-window"
local systemMonitor = terminal .. " -e btop"
local fileManager = terminal .. " --title=Yazi -e /sbin/yazi"
local musicPlayer = "spotify-launcher"
local toggleMenu = "~/.config/rofi/scripts/rofi-toggle.sh"
local zenAI = "~/.config/rofi/scripts/zen-ai.sh"
local editor = terminal .. " -e /sbin/nvim"
local browser = "zen-browser"
local bluetui = terminal .. " -e /sbin/bluetui"
local impala = terminal .. " -e /sbin/impala"
local fastfetch = terminal
	.. " --title='fastfetch popup' -e /usr/bin/zsh -i -c 'printf \"\\e[?25l\"; fastfetch; read -k 1 -s'"

local mainMod = "SUPER"

-- Apps
hl.bind(mainMod .. " + Q", hl.dsp.exec_cmd(terminal))
hl.bind(mainMod .. " + N", hl.dsp.exec_cmd(editor))
hl.bind(mainMod .. " + B", hl.dsp.exec_cmd(browser))
hl.bind(mainMod .. " + E", hl.dsp.exec_cmd(fileManager))
hl.bind(mainMod .. " + M", hl.dsp.exec_cmd(musicPlayer))
hl.bind(mainMod .. " + SPACE", hl.dsp.exec_cmd(toggleMenu))
hl.bind(mainMod .. " + V", hl.dsp.exec_cmd("cliphist list | rofi -dmenu | cliphist decode | wl-copy"))
hl.bind(mainMod .. " + period", hl.dsp.exec_cmd("rofi -modi emoji -show emoji -emoji-mode copy"))

-- Window management
hl.bind(mainMod .. " + C", hl.dsp.window.close())
hl.bind(mainMod .. " + F", hl.dsp.window.fullscreen())
hl.bind(mainMod .. " + P", hl.dsp.window.pseudo()) -- dwindle
hl.bind(mainMod .. " + SHIFT + F", hl.dsp.window.float({ action = "toggle" }))
hl.bind("SUPER + Tab", hl.dsp.window.cycle_next())
hl.bind("SUPER + SHIFT + Tab", hl.dsp.window.cycle_next({ next = false }))

-- Session
hl.bind(mainMod .. " + Escape", hl.dsp.exec_cmd("systemctl suspend"))
hl.bind(mainMod .. " + SHIFT + L", hl.dsp.exec_cmd("hyprlock"))
hl.bind(mainMod .. " + CTRL + SHIFT + M", hl.dsp.exec_cmd("hyprctl dispatch exit"))

-- Utilities
-- Physical O on both US and Hebrew layouts.
hl.bind(mainMod .. " + code:32", hl.dsp.exec_cmd("~/.config/waybar/scripts/avatar-menu.sh"))
hl.bind(mainMod .. " + A", hl.dsp.exec_cmd(zenAI))
hl.bind(mainMod .. " + W", hl.dsp.exec_cmd("~/.config/hypr/scripts/random-wallpaper.sh"))
hl.bind(mainMod .. " + SHIFT + C", hl.dsp.exec_cmd("~/.config/waybar/scripts/mikocal-toggle.sh"))
hl.bind(mainMod .. " + SHIFT + T", hl.dsp.exec_cmd("~/.config/waybar/scripts/mikotask-toggle.sh"))
hl.bind(mainMod .. " + SHIFT + B", hl.dsp.exec_cmd(bluetui))
hl.bind(mainMod .. " + SHIFT + W", hl.dsp.exec_cmd(impala))
hl.bind(mainMod .. " + SHIFT + D", hl.dsp.exec_cmd(fastfetch))
hl.bind(mainMod .. " + SHIFT + R", hl.dsp.exec_cmd("pkill waybar; setsid -f waybar"))
hl.bind(
	mainMod .. " + SHIFT + M",
	hl.dsp.exec_cmd([[
		battery="$(~/.local/bin/mouse-battery --wake)" || battery=unavailable
		case "$battery" in
			offline) message="Device is offline" ;;
			*) message="Battery: $battery" ;;
		esac
		notify-send -h string:x-canonical-private-synchronous:sys-notify "$message"
	]])
)
hl.bind("CTRL + SHIFT + Escape", hl.dsp.exec_cmd(systemMonitor))

-- Screenshot with grim + slurp, save and copy
hl.bind(
	mainMod .. " + SHIFT + P",
	hl.dsp.exec_cmd(
		'grim -g "$(slurp -d)" - | tee ~/Pictures/Screenshots/screenshot-$(date +%Y%m%d-%H%M%S).png | wl-copy && notify-send -u normal "Saved & copied"'
	)
)

-- Focus with HJKL
hl.bind(mainMod .. " + H", hl.dsp.focus({ direction = "left" }))
hl.bind(mainMod .. " + L", hl.dsp.focus({ direction = "right" }))
hl.bind(mainMod .. " + K", hl.dsp.focus({ direction = "up" }))
hl.bind(mainMod .. " + J", hl.dsp.focus({ direction = "down" }))

-- Workspaces 1-10
for i = 1, 10 do
	local key = i % 10 -- 0 maps to workspace 10
	hl.bind(mainMod .. " + " .. key, hl.dsp.focus({ workspace = i }))
	hl.bind(mainMod .. " + SHIFT + " .. key, hl.dsp.window.move({ workspace = i }))
end

-- Special workspace (scratchpad)
hl.bind(mainMod .. " + S", hl.dsp.workspace.toggle_special("magic"))
hl.bind(mainMod .. " + SHIFT + S", hl.dsp.window.move({ workspace = "special:magic" }))

-- Scroll workspaces
hl.bind(mainMod .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }))
hl.bind(mainMod .. " + mouse_up", hl.dsp.focus({ workspace = "e-1" }))

-- Move/resize with mouse
hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(), { mouse = true })
hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Volume (locked + repeating)
hl.bind(
	"XF86AudioRaiseVolume",
	hl.dsp.exec_cmd(
		"wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 2%+ && notify-send -h string:x-canonical-private-synchronous:sys-notify \"Volume: $(wpctl get-volume @DEFAULT_AUDIO_SINK@ | awk '{print int($2 * 100)}')%\""
	),
	{ locked = true, repeating = true }
)
hl.bind(
	"XF86AudioLowerVolume",
	hl.dsp.exec_cmd(
		"wpctl set-volume @DEFAULT_AUDIO_SINK@ 2%- && notify-send -h string:x-canonical-private-synchronous:sys-notify \"Volume: $(wpctl get-volume @DEFAULT_AUDIO_SINK@ | awk '{print int($2 * 100)}')%\""
	),
	{ locked = true, repeating = true }
)
hl.bind("XF86AudioMute", hl.dsp.exec_cmd("~/.local/bin/toggle-mute"), { locked = true, repeating = true })
hl.bind(
	"XF86AudioMicMute",
	hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"),
	{ locked = true, repeating = true }
)

-- Brightness (locked + repeating)
hl.bind("XF86MonBrightnessUp", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 2%+"), { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 2%-"), { locked = true, repeating = true })

-- Media (locked)
hl.bind("XF86AudioNext", hl.dsp.exec_cmd("playerctl next"), { locked = true })
hl.bind("XF86AudioPlay", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPrev", hl.dsp.exec_cmd("playerctl previous"), { locked = true })
