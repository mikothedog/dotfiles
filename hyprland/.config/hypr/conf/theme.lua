-- Load one palette per config refresh for appearance and window rules.
local state = os.getenv("XDG_STATE_HOME")
if not state or state == "" then
	state = os.getenv("HOME") .. "/.local/state"
end
local ok, colors = pcall(dofile, state .. "/theme/current/hypr/colors.lua")
if not ok or type(colors) ~= "table" then
	-- Use the miko palette until the generated theme is available.
	return {
		active_border = { colors = { "rgb(E0DADC)", "rgb(F0D3DF)" }, angle = 45 },
		inactive_border = "rgba(595959AA)",
		shadow = 0xEE1A1A1A,
		calendar_border = "rgb(363636)",
	}
end

-- Earlier builds stored the gradient in legacy Hyprlang syntax.
if type(colors.active_border) == "string" then
	local first, second, angle = colors.active_border:match("^(rgb%(%x+%)) (rgb%(%x+%)) (%d+)deg$")
	assert(first, "Invalid theme active border gradient")
	colors.active_border = { colors = { first, second }, angle = tonumber(angle) }
end
return colors
