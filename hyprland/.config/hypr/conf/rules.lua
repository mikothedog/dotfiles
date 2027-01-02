-- Window Rules
-- See https://wiki.hypr.land/Configuring/Basics/Window-Rules/
local colors = require("conf/theme")

hl.window_rule({
	name = "miko-drawers",
	match = {
		class = "^io[.]github[.]mikothedog[.](mikocal|mikocodex|mikotask|mikoai|sentinel|mikodoctor)$",
	},
	float = true,
	size = { "monitor_w*0.42", "monitor_h*0.6" },
	move = { "(monitor_w-window_w)*0.5", "30" },
	border_size = 0,
	rounding = 10,
	rounding_power = 1.75,
})

hl.window_rule({
	name = "ghostty-opacity",
	match = { class = "com.mitchellh.ghostty" },
	opacity = "0.99 0.98", -- active inactive
})

hl.window_rule({
	name = "spotify-opacity",
	match = { class = "spotify" },
	opacity = "0.96 0.96", -- active inactive
})

-- Keep normal rounding for a single tiled window
hl.window_rule({
	name = "no-gaps-wtv1",
	match = { float = false, workspace = "w[tv1]" },
	border_size = 0,
})
hl.window_rule({
	name = "no-gaps-f1",
	match = { float = false, workspace = "f[1]" },
	border_size = 0,
	rounding = 0,
})
hl.window_rule({
	name = "yazi-float",
	match = {
		class = "com.mitchellh.ghostty",
		initial_title = "Yazi",
	},
	float = true,
	size = { "monitor_w*0.42", "monitor_h*0.6" },
	move = { "(monitor_w-window_w)*0.5", "30" },
	border_size = 0,
	rounding = 10,
	rounding_power = 1.75,
})
hl.window_rule({
	name = "media-viewers",
	match = { class = "^(Nsxiv|mpv)$" },
	float = true,
	move = { "(monitor_w-window_w)*0.5", "30" },
	border_size = 0,
	rounding = 10,
	rounding_power = 1.75,
})
hl.window_rule({
	name = "tone3000-float",
	match = {
		class = "TONE3000",
	},
	float = true,
	size = { 1026, 612 },
	center = true,
	rounding = 10,
	rounding_power = 1.75,
})
hl.window_rule({
	name = "waybar-calendar",
	match = {
		class = "com.waybar.calendar",
	},
	float = true,
	border_size = 5,
	border_color = colors.calendar_border,
	rounding = 10,
	rounding_power = 1.75,
})
hl.window_rule({
	name = "fastfetch-popup-rule",
	match = {
		title = "fastfetch popup",
	},
	size = { "monitor_w*0.55", "monitor_h*0.48" },
	rounding = 10,
	rounding_power = 1.75,
	float = true,
	center = true,
})

-- Workspace Rules
-- See https://wiki.hypr.land/Configuring/Basics/Workspace-Rules/

-- Smart gaps: remove gaps when only one window is present
-- hl.workspace_rule({ workspace = "w[tv1]", gaps_out = 0, gaps_in = 0 })
-- hl.workspace_rule({ workspace = "f[1]", gaps_out = 0, gaps_in = 0 })
