-- See https://wiki.hypr.land/Configuring/Basics/Monitors/

hl.monitor({
	output = "HDMI-A-2",
	mode = "3840x2160@120",
	position = "auto",
	scale = 2,
})

-- Fallback for other outputs.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })
