-- Load one palette per config refresh for appearance and window rules.
local state = os.getenv("XDG_STATE_HOME")
if not state or state == "" then
	state = os.getenv("HOME") .. "/.local/state"
end
local colors = dofile(state .. "/theme/current/hypr/colors.lua")

-- Earlier builds stored the gradient in legacy Hyprlang syntax.
if type(colors.active_border) == "string" then
	local first, second, angle = colors.active_border:match("^(rgb%(%x+%)) (rgb%(%x+%)) (%d+)deg$")
	assert(first, "Invalid theme active border gradient")
	colors.active_border = { colors = { first, second }, angle = tonumber(angle) }
end
return colors
