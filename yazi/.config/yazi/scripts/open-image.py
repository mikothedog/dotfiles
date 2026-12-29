#!/usr/bin/python3 -S
"""Open an image at native size in a window suited to the focused monitor."""

import ctypes
import json
import os
import subprocess
import sys


def screen_size():
    data = subprocess.check_output(
        ["hyprctl", "-j", "--batch", "monitors ; getoption xwayland:force_zero_scaling"],
        text=True,
    )
    # Batch replies are consecutive JSON documents.
    monitors, end = json.JSONDecoder().raw_decode(data)
    option = json.loads(data[end:])
    monitor = next(m for m in monitors if m["focused"])
    width, height = monitor["width"], monitor["height"]
    if monitor["transform"] % 2:
        width, height = height, width
    unscaled = option.get("bool", option.get("int"))
    scale = 1 if unscaled else monitor["scale"]
    return width / scale, height / scale


def image_size(path):
    # Imlib2 defers pixel decoding until the image is drawn.
    lib = ctypes.CDLL("libImlib2.so.1")
    lib.imlib_load_image.restype = ctypes.c_void_p
    lib.imlib_context_set_image.argtypes = [ctypes.c_void_p]
    lib.imlib_context_set_image.restype = None
    image = lib.imlib_load_image(os.fsencode(path))
    if not image:
        raise ValueError("Unknown image dimensions")
    lib.imlib_context_set_image(image)
    return lib.imlib_image_get_width(), lib.imlib_image_get_height()


def geometry(width, height, sw, sh):
    ratio = min(1, 0.9 * sw / width, 0.9 * sh / height)
    # Pad small or narrow images without stretching the picture.
    w = max(sw / 3, width * ratio)
    h = max(sh / 3, height * ratio)
    return f"{int(w)}x{int(h)}"


def main():
    paths = [os.path.abspath(p) for p in sys.argv[1:]]
    args = ["nsxiv", "-a", "-b", "-s", "d"]
    try:
        args.extend(["-g", geometry(*image_size(paths[0]), *screen_size())])
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError,
            StopIteration, ZeroDivisionError):
        # Keep the viewer usable outside Hyprland or with an unknown format.
        pass
    # nsxiv needs XWayland even when the terminal runs on native Wayland.
    if not os.environ.get("WAYLAND_DISPLAY"):
        os.execvp("nsxiv", args + paths)

    result = subprocess.run(args + paths, stderr=subprocess.PIPE)
    if b"Error opening X display" not in result.stderr:
        sys.stderr.buffer.write(result.stderr)
        sys.exit(result.returncode)

    os.execvp("mpv", [
        "mpv", "--gpu-context=wayland", "--no-border", "--no-audio",
        "--autofit-smaller=33%x33%", "--autofit-larger=90%x90%",
        "--image-display-duration=inf", "--loop-file=inf", "--", *paths,
    ])


if __name__ == "__main__":
    main()
