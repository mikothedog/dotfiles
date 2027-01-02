"""Report network connections and default-route transmit throughput to Waybar."""

from html import escape
import json
import unicodedata
import os
from pathlib import Path
import re
import select
import shutil
import socket
import subprocess
import sys
import time


NET = Path("/sys/class/net")
IWD = "net.connman.iwd"
PROBES = ("1.1.1.1", "2606:4700:4700::1111")


def output(args):
    result = subprocess.run(args, capture_output=True, text=True, errors="replace",
                            timeout=1, check=True, env={**os.environ, "LC_ALL": "C"})
    return result.stdout


def read_json(*args):
    try:
        return json.loads(output(args))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def default_route():
    # These are kernel route lookups. They do not contact the destination.
    for probe in PROBES:
        matches = read_json("ip", "-j", "route", "get", "fibmatch", probe)
        if not matches or matches[0].get("dst") != "default":
            continue
        routes = read_json("ip", "-j", "route", "get", probe)
        if not routes:
            continue
        route = routes[0]
        iface = route.get("dev")
        if not iface or not route.get("prefsrc", route.get("src")):
            continue
        try:
            if (NET / iface / "carrier").read_text().strip() == "0":
                continue
        except OSError:
            pass
        return route
    return None


def is_wireless(iface):
    return any((NET / iface / entry).exists() for entry in ("phy80211", "wireless"))


def secondary_route(primary):
    if primary is None:
        return None
    primary_is_wifi = is_wireless(primary["dev"])
    for family, probe in zip(("-4", "-6"), PROBES):
        for route in read_json("ip", "-j", family, "route", "show", "default") or []:
            iface = route.get("dev")
            if (not iface or iface == primary["dev"] or "linkdown" in route.get("flags", [])
                    or is_wireless(iface) == primary_is_wifi):
                continue
            try:
                if (NET / iface / "carrier").read_text().strip() != "1":
                    continue
                if primary_is_wifi and (NET / iface / "type").read_text().strip() != "1":
                    continue
            except OSError:
                continue
            routes = read_json("ip", "-j", family, "route", "get", probe, "oif", iface)
            if routes and routes[0].get("prefsrc", routes[0].get("src")):
                return routes[0]
    return None


def bus_call(path, interface, method):
    result = read_json("busctl", "--system", "--auto-start=no", "--json=short",
                       "call", IWD, path, interface, method)
    return result["data"][0] if result and result.get("data") else {}


def property_value(properties, key):
    return properties.get(key, {}).get("data")


def iwd_objects():
    return bus_call("/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")


def iwd_link(iface):
    objects = iwd_objects()
    for path, interfaces in objects.items():
        if property_value(interfaces.get(IWD + ".Device", {}), "Name") != iface:
            continue
        station = interfaces.get(IWD + ".Station", {})
        network_path = property_value(station, "ConnectedNetwork")
        network = objects.get(network_path, {}).get(IWD + ".Network", {})
        ssid = property_value(network, "Name")
        if not ssid:
            return None, None, None
        diagnostics = bus_call(path, IWD + ".StationDiagnostic", "GetDiagnostics")
        return (ssid, property_value(diagnostics, "ConnectedBss"),
                property_value(diagnostics, "RSSI"))
    return None, None, None


def wireless_link(iface):
    ssid, bssid, rssi = iwd_link(iface)
    # iw is optional and also works when a different Wi-Fi manager is in use.
    if (ssid is None or bssid is None or rssi is None) and shutil.which("iw"):
        try:
            info = output(("iw", "dev", iface, "link"))
        except (OSError, subprocess.SubprocessError):
            info = ""
        connected = re.search(r"^Connected to ([0-9a-f:]+)", info, re.MULTILINE)
        if connected:
            name = re.search(r"^\s*SSID: ([^\r\n]*)", info, re.MULTILINE)
            signal = re.search(r"^\s*signal: (-?\d+) dBm", info, re.MULTILINE)
            ssid = ssid or (name[1] if name else None)
            bssid = bssid or connected[1]
            if rssi is None and signal:
                rssi = int(signal[1])
    if rssi is None:
        try:
            for line in Path("/proc/net/wireless").read_text().splitlines()[2:]:
                device, _, values = line.partition(":")
                if device.strip() == iface:
                    rssi = float(values.split()[2].rstrip("."))
                    break
        except (OSError, ValueError, IndexError):
            pass
    # Map -100 dBm through -50 dBm onto the 0–100 display range.
    percent = round(max(0, min(100, 2 * (rssi + 100)))) if rssi is not None else None
    return ssid, bssid, percent


def rate_label(rate):
    if rate is None:
        return "—"
    for divisor, unit in ((10**9, "GB/S"), (10**6, "MB/S"), (10**3, "KB/S")):
        if rate >= divisor:
            return f"{rate / divisor:.1f} {unit}"
    return f"{rate:.0f} B/S"


class Throughput:
    def __init__(self):
        self.reset()

    def reset(self):
        self.link = self.count = self.at = self.rate = None

    def sample(self, iface):
        try:
            device = NET / iface
            key = (iface, int((device / "ifindex").read_text()))
            count = int((device / "statistics/tx_bytes").read_text())
        except (OSError, ValueError):
            self.reset()
            return None
        now = time.monotonic()
        if key != self.link or count < self.count:
            self.link, self.count, self.at, self.rate = key, count, now, None
        elif now - self.at >= 0.8:
            self.rate = (count - self.count) / (now - self.at)
            self.count, self.at = count, now
        return self.rate


def label_text(value):
    return "".join(" " if ord(char) < 32 or ord(char) == 127 else char for char in value)


def short_label(value, limit):
    # Allow for wide glyphs in non-Latin network names.
    cells = 0
    for index, char in enumerate(value):
        cells += 2 if unicodedata.east_asian_width(char) in ("F", "W", "A") else 1
        if cells > limit:
            return escape(value[:index - 1] + "…")
    return escape(value)


def snapshot(throughput, route, wifi, secondary=None):
    toggle_hint = "Right-click toggles Wi-Fi through iwd."
    if route is None:
        throughput.reset()
        return {"text": "󰤮 OFFLINE", "tooltip": "No usable default route\n" + toggle_hint,
                "class": "disconnected"}

    iface = route["dev"]
    name = short_label(label_text(iface.upper()), 8)
    speed = rate_label(throughput.sample(iface))
    fields = []
    connections = (route, secondary) if secondary else (route,)
    for connection in connections:
        interface_label = "Default route" if secondary and connection is route else "Interface"
        fields.extend((f"{interface_label}: {connection['dev']}",
                       f"IP: {connection.get('prefsrc', connection.get('src'))}"))
        if connection.get("gateway"):
            fields.append(f"Gateway: {connection['gateway']}")
        if secondary:
            fields.append("")
    if wifi is not None:
        ssid, bssid, strength = wifi
        label = label_text(ssid) if ssid else "WI-FI"
        shown_ssid = short_label(label, 11)
        signal = f"{strength}%" if strength is not None else "—"
        if secondary:
            uplink = "Wi-Fi" if is_wireless(iface) else "LAN"
            text = f" {shown_ssid} · 󰈀 LAN\n{signal} · {uplink} UP: {speed}"
        else:
            text = f" {shown_ssid} · {name}\n{signal} · UP: {speed}"
        if ssid:
            fields.append(f"SSID: {label}")
        if strength is not None:
            fields.append(f"Signal: {strength}%")
        if bssid:
            fields.append(f"BSSID: {bssid}")
        state = "wifi-ethernet" if secondary else "wifi"
    else:
        text = f"󰈀 {name} · CONNECTED\nUP: {speed} · LAN"
        state = "wired"
    fields.append(toggle_hint)
    return {"text": text, "tooltip": escape("\n".join(fields)), "class": state}


def route_events():
    # RTMGRP_LINK, IPv4/IPv6 addresses and routes.
    groups = 1 | 0x10 | 0x40 | 0x100 | 0x400
    events = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, socket.NETLINK_ROUTE)
    events.bind((0, groups))
    events.setblocking(False)
    return events


def watch():
    throughput = Throughput()
    previous = route = secondary = wifi = None
    refresh = signal_refresh = 0
    try:
        events = route_events()
    except OSError:
        events = None
    while True:
        now = time.monotonic()
        if now >= refresh:
            route = default_route()
            secondary = secondary_route(route)
            refresh = now + (60 if events else 4)
            signal_refresh = 0
        if now >= signal_refresh:
            wifi = None
            for connection in (route, secondary):
                if connection and is_wireless(connection["dev"]):
                    wifi = wireless_link(connection["dev"])
                    break
            signal_refresh = now + 4
        card = snapshot(throughput, route, wifi, secondary)
        if card != previous:
            print(json.dumps(card), flush=True)
            previous = card
        wait = max(0, min(refresh, signal_refresh, now + 1) - time.monotonic())
        if select.select([events] if events else [], [], [], wait)[0]:
            try:
                for _ in range(128):
                    events.recv(65536)
            except BlockingIOError:
                pass
            except OSError:
                events.close()
                events = None
            refresh = 0


def open_settings():
    if shutil.which("nm-connection-editor"):
        os.execvp("nm-connection-editor", ["nm-connection-editor"])
    for app in ("nmtui", "impala"):
        if shutil.which(app):
            os.execvp("ghostty", ["ghostty", "+new-window", "-e", app])


def notify_wifi(title, message=""):
    try:
        subprocess.run(("notify-send", "--app-name=Waybar", "--icon=network-wireless",
                        title, escape(message)), timeout=3, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"Waybar Wi-Fi notification: {error}", file=sys.stderr)


def set_iwd_power(path, interface, enabled):
    subprocess.run(("busctl", "--system", "--auto-start=no", "set-property",
                    IWD, path, interface, "Powered", "b", "true" if enabled else "false"),
                   capture_output=True, text=True, timeout=5, check=True)


def notify_wifi_connection(device_paths):
    deadline = time.monotonic() + 10
    while True:
        objects = iwd_objects()
        devices = [objects.get(path, {}) for path in device_paths]
        for interfaces in devices:
            station = interfaces.get(IWD + ".Station", {})
            if property_value(station, "State") == "connected":
                path = property_value(station, "ConnectedNetwork")
                network = objects.get(path, {}).get(IWD + ".Network", {})
                ssid = property_value(network, "Name")
                notify_wifi("Wi-Fi connected", f"Connected to {ssid}" if ssid else "")
                return
        # Another click may have switched Wi-Fi off while it was connecting.
        if objects and all(property_value(device.get(IWD + ".Device", {}), "Powered") is False
                           for device in devices):
            return
        if time.monotonic() >= deadline:
            notify_wifi("Wi-Fi enabled", "No Wi-Fi connection yet.")
            return
        time.sleep(0.5)


def toggle_wifi():
    device_interface = IWD + ".Device"
    adapter_interface = IWD + ".Adapter"
    objects = iwd_objects()
    devices = {
        path: interfaces[device_interface]
        for path, interfaces in objects.items()
        if device_interface in interfaces
    }
    if not devices:
        notify_wifi("Wi-Fi toggle failed", "iwd did not report a Wi-Fi device.")
        return

    blocked_adapters = {
        path for path, interfaces in objects.items()
        if property_value(interfaces.get(adapter_interface, {}), "Powered") is False
    }
    enable = not any(property_value(device, "Powered") and
                     property_value(device, "Adapter") not in blocked_adapters
                     for device in devices.values())
    try:
        if enable:
            for path in {property_value(device, "Adapter") for device in devices.values()} & blocked_adapters:
                set_iwd_power(path, adapter_interface, True)
        for path, device in devices.items():
            if enable or property_value(device, "Powered"):
                set_iwd_power(path, device_interface, enable)
    except (OSError, subprocess.SubprocessError) as error:
        detail = (getattr(error, "stderr", None) or str(error)).strip()
        print(f"Waybar Wi-Fi toggle: {detail}", file=sys.stderr)
        notify_wifi("Wi-Fi toggle failed", detail)
        return

    if enable:
        notify_wifi_connection(devices)
    else:
        notify_wifi("Wi-Fi disconnected", "Wi-Fi is off.")


if __name__ == "__main__":
    try:
        {"watch": watch, "settings": open_settings, "toggle-wifi": toggle_wifi}[sys.argv[1]]()
    except BrokenPipeError:
        sys.exit(0)
