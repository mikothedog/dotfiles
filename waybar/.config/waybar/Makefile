all: theme.css scripts/avatar.so scripts/mikocodex.so scripts/active-window.so scripts/active-window.json $(HOME)/.local/bin/waybar-guitar

scripts/avatar.so scripts/mikocodex.so: scripts/avatar-image.h

scripts/%.so: scripts/%.c scripts/waybar-cffi.h
	$(CC) -std=c11 -Wall -Wextra -fPIC -shared -Wl,-z,defs -o $@ $< \
	    $(shell pkg-config --cflags --libs gtk+-3.0 gio-unix-2.0 json-glib-1.0)

scripts/active-window.json: Makefile
	printf '{"cffi/mikocodex":{"module_path":"%s/scripts/mikocodex.so"},"cffi/avatar":{"module_path":"%s/scripts/avatar.so"},"cffi/active-window":{"module_path":"%s/scripts/active-window.so"}}\n' "$(CURDIR)" "$(CURDIR)" "$(CURDIR)" > $@

.PHONY: theme.css
theme.css:
	ln -sfn "$${XDG_STATE_HOME:-$$HOME/.local/state}/theme/current/waybar/colors.css" $@

$(HOME)/.local/bin/waybar-guitar: scripts/waybar-guitar/main.c Makefile
	mkdir -p $(@D)
	$(CC) -std=gnu11 -O2 -Wall -Wextra -o $@.tmp $< \
	    $(shell pkg-config --cflags --libs libpipewire-0.3) -lm
	mv -f $@.tmp $@
