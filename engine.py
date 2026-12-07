"""Settings file, Windows integration and the background thread that drives OpenRGB."""
import base64
import copy
import ctypes
import glob
import json
import os
import re
import socket
import struct
import subprocess
import sys
import threading
import time

from openrgb import OpenRGBClient
from openrgb.utils import RGBColor

from asus_keyboard import AsusKeyboard, find_keyboards
from effects import COLOR_MODES, DEFAULT_FX, EFFECTS, compute_colors, is_animated

FROZEN = getattr(sys, "frozen", False)  # True when packaged by PyInstaller
APP_DIR = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))
APPDATA = os.environ.get("APPDATA") or APP_DIR
# Settings live in %APPDATA%\RGB Hub so that they survive updates and reinstalls
DATA_DIR = os.path.join(APPDATA, "RGB Hub")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
OPENRGB_USER_DIR = os.path.join(APPDATA, "OpenRGB")
# OpenRGB loads plugins from its settings folder. When it runs as administrator, that folder must be
# one that only administrators can change: this one is inside Program Files.
OPENRGB_PROTECTED_DIR = os.path.join(APP_DIR, "openrgb-config")
START_OPENRGB, DETECT_NZXT = "--start-openrgb", "--detect-nzxt"
TASK_NAME = "RGB Hub"
HOST, PORT = "127.0.0.1", 6742
FPS = 30
CHECK_DEVICES_SEC = 3
RESEND_SEC = 3  # unchanged colors are still sent this often, in case a device forgot them
PACKET_RESCAN_DEVICES = 140  # OpenRGB 1.x SDK packet that openrgb-python does not wrap
NZXT = "NZXT"
# The NZXT detectors of OpenRGB 1.1, for the first start, when it has not written its own list yet
NZXT_DETECTORS = [NZXT + " " + name for name in (
    "B650E Motherboard", "Hue 2", "Hue 2 Ambient", "Hue 2 Motherboard", "Hue+", "Kraken 2024 ELITE Series RGB",
    "Kraken M2", "Kraken X2", "Kraken X3 Series", "Kraken X3 Series RGB", "Lift", "RGB & Fan Controller",
    "RGB & Fan Controller 2024", "RGB Controller", "Smart Device V1", "Smart Device V2")]
KEYBOARD_RETRY_SEC = 30
MAX_ZONE_LEDS = 2000
SHUFFLE_INTERVALS = (30, 60, 300, 600)
THEMES = ("system", "light", "dark")


def system_program(*parts):
    """Full path in System32, so that a program with the same name elsewhere is never run (elevated)."""
    buffer = ctypes.create_unicode_buffer(260)
    ctypes.windll.kernel32.GetSystemDirectoryW(buffer, len(buffer))
    return os.path.join(buffer.value, *parts)


# ---------- Settings file ----------

def _valid(key, value):
    if key == "effect":
        return isinstance(value, str) and value in EFFECTS
    if key in ("color1", "color2"):
        return isinstance(value, str) and re.fullmatch("#[0-9a-fA-F]{6}", value) is not None
    if key.endswith("_mode"):
        return value in COLOR_MODES
    if key == "reverse":
        return isinstance(value, bool)
    return isinstance(value, (int, float)) and 0 <= value <= 100


def clean_fx(fx):
    """Effect settings with every missing, unknown or damaged value replaced by its default."""
    fx = fx if isinstance(fx, dict) else {}
    return {k: fx[k] if k in fx and _valid(k, fx[k]) else default for k, default in DEFAULT_FX.items()}


def clean_fx_map(value):
    return {k: clean_fx(v) for k, v in value.items()} if isinstance(value, dict) else {}


def load_config():
    """The saved settings. Damaged parts fall back to defaults, so a bad file never stops the program."""
    saved = {}
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            saved = json.load(f)
        if not isinstance(saved, dict):
            raise ValueError("settings are not an object")
        saved.setdefault("theme", "dark")  # version 1.0 was always dark; keep it that way when updating
    except ValueError:
        saved = {}
        try:
            os.replace(CONFIG_PATH, CONFIG_PATH + ".bad")  # keep it: the next save would overwrite it
        except OSError:
            pass
    except OSError:
        pass

    def get(key, kind, default):
        return saved[key] if isinstance(saved.get(key), kind) else default

    interval = get("shuffle", dict, {}).get("interval")
    return {
        "global": clean_fx(saved.get("global")),
        "overrides": clean_fx_map(saved.get("overrides")),
        "disabled": [k for k in get("disabled", list, []) if isinstance(k, str)],
        "power": get("power", bool, True),
        "zone_sizes": {k: n for k, n in get("zone_sizes", dict, {}).items()
                       if "|" in k and type(n) is int and 0 <= n <= MAX_ZONE_LEDS},
        "profiles": {name: {"global": clean_fx(p.get("global")), "overrides": clean_fx_map(p.get("overrides"))}
                     for name, p in get("profiles", dict, {}).items() if isinstance(p, dict)},
        "shuffle": {"enabled": get("shuffle", dict, {}).get("enabled") is True,
                    "interval": interval if interval in SHUFFLE_INTERVALS else 60},
        "language": saved.get("language") if saved.get("language") in ("zh", "en") else None,  # None = same as Windows
        "theme": saved.get("theme") if saved.get("theme") in THEMES else "system",
        "close_to_tray": get("close_to_tray", bool, True),
        "ignore_nzxt": get("ignore_nzxt", bool, True),
    }


def save_config(cfg):
    write_json(CONFIG_PATH, cfg, 2)


def write_json(path, data, indent):
    """Write through a temporary file, so a crash never leaves half a file behind."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)
    os.replace(tmp, path)


def set_nzxt_detection(config_dir, enabled):
    """Switch OpenRGB's own NZXT detectors, so that it does not even open those devices.
    Must happen while OpenRGB is not running, because it only reads this file when it starts."""
    path = os.path.join(config_dir, "OpenRGB.json")
    try:
        with open(path, encoding="utf-8") as f:
            settings = json.load(f)
    except FileNotFoundError:
        settings = {}
    except (OSError, ValueError):
        return
    detectors = settings.setdefault("Detectors", {}).setdefault("detectors", {})
    names = {k for k in detectors if k.startswith(NZXT)} | set(NZXT_DETECTORS)
    if any(detectors.get(k, True) != enabled for k in names):
        detectors.update(dict.fromkeys(names, enabled))
        try:
            write_json(path, settings, 4)
        except OSError:
            pass


# ---------- Start with Windows ----------
# A scheduled task with highest privileges starts RGB Hub at logon without a UAC prompt.

def launch_command(options="--minimized"):
    """(program, arguments) that start RGB Hub itself."""
    if FROZEN:
        return sys.executable, options
    script = os.path.join(APP_DIR, "rgb_hub.pyw")
    return sys.executable.replace("python.exe", "pythonw.exe"), f'"{script}" {options}'


def autostart_command():
    """Program the scheduled task runs, or None when there is no task."""
    r = subprocess.run([system_program("schtasks.exe"), "/query", "/tn", TASK_NAME, "/xml"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode != 0:
        return None
    utf16 = r.stdout[:2] in (b"\xff\xfe", b"\xfe\xff")
    xml = r.stdout.decode("utf-16" if utf16 else "mbcs", errors="ignore")
    start = xml.find("<Command>")
    return xml[start + 9:xml.find("</Command>")].strip().strip('"') if start >= 0 else ""


def autostart_script(enabled, exe, args, folder):
    """PowerShell that creates or removes the task."""
    def q(s):
        return "'" + s.replace("'", "''") + "'"

    # Only Windows' own modules: a module in the user's folder would run as administrator
    script = r'$env:PSModulePath = "$PSHOME\Modules"; '
    if enabled:
        # Named here, because the elevated shell may belong to a different administrator account
        user = q(f"{os.environ.get('USERDOMAIN', '.')}\\{os.environ.get('USERNAME', '')}")
        script += (
            f"Register-ScheduledTask -TaskName {q(TASK_NAME)} -Force "
            f"-Action (New-ScheduledTaskAction -Execute {q(exe)} -Argument {q(args)} -WorkingDirectory {q(folder)}) "
            f"-Trigger (New-ScheduledTaskTrigger -AtLogOn -User {user}) "
            f"-Principal (New-ScheduledTaskPrincipal -UserId {user} -LogonType Interactive -RunLevel Highest) "
            "-Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries "
            "-ExecutionTimeLimit ([TimeSpan]::Zero))"
        )
    else:
        script += f"Unregister-ScheduledTask -TaskName {q(TASK_NAME)} -Confirm:$false"
    return script


def set_autostart(enabled):
    """Create or remove the task (one UAC prompt). Returns False when the prompt was declined."""
    script = autostart_script(enabled, *launch_command(), APP_DIR)
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    return ctypes.windll.shell32.ShellExecuteW(
        None, "runas", system_program("WindowsPowerShell", "v1.0", "powershell.exe"),
        f"-NoProfile -WindowStyle Hidden -EncodedCommand {encoded}", None, 0) > 32


# ---------- OpenRGB ----------

class EngineError(Exception):
    """Carries an i18n key, so that the interface can show it in the current language."""


def find_openrgb_exe():
    hits = glob.glob(os.path.join(glob.escape(APP_DIR), "openrgb", "**", "OpenRGB.exe"), recursive=True)
    return hits[0] if hits else None


def start_openrgb(detect_nzxt, elevated):
    """Start the server. An elevated one comes from RGB Hub itself, started again with START_OPENRGB:
    that way one UAC prompt covers both the protected settings and OpenRGB."""
    exe = find_openrgb_exe()
    args = [exe, "--server", "--startminimized", "--noautoconnect", "--server-host", HOST]
    config_dir = OPENRGB_USER_DIR
    if elevated and FROZEN:
        config_dir = OPENRGB_PROTECTED_DIR
        os.makedirs(config_dir, exist_ok=True)
        args += ["--config", config_dir]
    set_nzxt_detection(config_dir, detect_nzxt)
    subprocess.Popen(args, cwd=os.path.dirname(exe), creationflags=subprocess.CREATE_NO_WINDOW)


def device_keys(devices):
    """Unique names: devices with the same name (two RAM sticks) get #1, #2."""
    names = [d.name for d in devices]
    seen, keys = {}, []
    for name in names:
        seen[name] = seen.get(name, 0) + 1
        keys.append(name if names.count(name) == 1 else f"{name} #{seen[name]}")
    return keys


class Engine(threading.Thread):
    """Renders the effects and sends them to OpenRGB.

    Two locks: `io` is held during any exchange with OpenRGB (a rescan takes seconds),
    `state_lock` only while the settings are swapped, so the window never waits for hardware.
    """

    def __init__(self, state, events):
        super().__init__(daemon=True)
        self.io = threading.RLock()
        self.state_lock = threading.Lock()
        self.state = copy.deepcopy(state)
        self.events = events
        self.client = None
        self.controlled = []  # [(key, device)]
        self.sent = {}  # key -> (colors, time)
        self.keyboards = []  # driven directly, because OpenRGB does not know them
        self.keyboard_retry = 0  # no keyboards are opened before this time
        self.known_list = None  # client.devices as it was when the devices were prepared
        self.last_check = 0
        self.admin_denied = False
        self.running = True

    def status(self, level, key, **values):
        self.events.put(("status", (level, key, values)))

    def set_state(self, state):
        state = copy.deepcopy(state)
        with self.state_lock:
            self.state = state

    def _snapshot(self):
        with self.state_lock:
            return self.state

    def _is_ignored(self, name):
        return self._snapshot()["ignore_nzxt"] and name.startswith(NZXT)

    # --- Connecting ---
    def _open_client(self):
        try:
            return OpenRGBClient(HOST, PORT, "RGB Hub")
        except Exception:
            pass
        if self._server_is_running():  # busy, for example still detecting: wait instead of starting a second one
            return self._wait_for_server()
        if not find_openrgb_exe():
            raise EngineError("err.no_openrgb")
        self.status("busy", "st.launching")
        detect_nzxt = not self._snapshot()["ignore_nzxt"]
        # RAM lighting (SMBus) needs administrator rights. If the prompt is declined, carry on
        # without them and do not ask again until RGB Hub is restarted.
        if not self.admin_denied:
            exe, args = launch_command(START_OPENRGB + (f" {DETECT_NZXT}" if detect_nzxt else ""))
            self.admin_denied = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, args, APP_DIR, 0) <= 32
        if self.admin_denied:
            start_openrgb(detect_nzxt, elevated=False)
        return self._wait_for_server()

    @staticmethod
    def _server_is_running():
        try:
            socket.create_connection((HOST, PORT), timeout=1).close()
            return True
        except OSError:
            return False

    def _wait_for_server(self):
        deadline = time.monotonic() + 60
        while self.running and time.monotonic() < deadline:
            time.sleep(1)
            try:
                return OpenRGBClient(HOST, PORT, "RGB Hub")
            except Exception:
                continue
        raise EngineError("err.no_reply")

    def _wait_for_devices(self, client):
        """Wait until the device count stays the same twice in a row. Detection can pause for
        longer than that (slow memory buses), so _check_devices picks up whatever comes later."""
        count, stable = -1, 0
        for _ in range(12):
            client.update()
            stable = stable + 1 if len(client.devices) == count else 0
            count = len(client.devices)
            if stable >= 2 and count:
                break
            time.sleep(1.5)

    def _check_devices(self):
        """Notice devices that OpenRGB added or removed. The client library makes a new list then."""
        with self.io:
            self.last_check = time.monotonic()
            self.client.comms.requestDeviceNum()
            changed = self._find_keyboards() or self.client.devices is not self.known_list
            if changed and None not in self.client.devices:
                self._prepare_devices()
                self._announce_connected()

    def _find_keyboards(self):
        if time.monotonic() < self.keyboard_retry:
            return False
        found = find_keyboards([k.path for k in self.keyboards])
        self.keyboards += found
        return bool(found)

    def _prepare_devices(self):
        self.known_list = self.client.devices
        self._find_keyboards()
        devices = [d for d in self.client.devices if not self._is_ignored(d.name)]
        names = {d.name for d in devices}
        devices += [k for k in self.keyboards if k.name not in names]  # in case OpenRGB learns to control them
        self.controlled = list(zip(device_keys(devices), devices))
        for d in devices:
            try:
                d.set_custom_mode()
            except Exception:
                pass
        for key, n in self._snapshot()["zone_sizes"].items():
            self._resize(*key.split("|", 1), n)
        self.sent.clear()

    def _announce(self):
        self.events.put(("devices", [{
            "key": key,
            "name": d.name,
            "type": d.type.name,
            "leds": len(d.leds),
            "zones": [(z.name, z.num_leds, z.leds_max) for z in d.data.zones if z.leds_min != z.leds_max],
        } for key, d in self.controlled]))

    def _announce_connected(self):
        self._announce()
        self.status("ok", "st.connected_no_admin" if self.admin_denied else "st.connected", count=len(self.controlled))

    def connect(self):
        self.status("busy", "st.connecting")
        client = self._open_client()
        self.status("busy", "st.detecting")
        with self.io:
            self._wait_for_devices(client)
            self.client = client
            self._prepare_devices()
            self._announce_connected()

    def rescan(self):
        try:
            with self.io:
                if not self.client:
                    raise EngineError("err.not_connected")
                self.status("busy", "st.rescanning")
                comms = self.client.comms
                with comms.lock:
                    comms.sock.send(struct.pack("ccccIII", b"O", b"R", b"G", b"B", 0, PACKET_RESCAN_DEVICES, 0))
                time.sleep(1)
                self._wait_for_devices(self.client)
                self._prepare_devices()
                self._announce_connected()
        except Exception as e:
            self.status("error", "st.scan_failed", error=e)
        finally:
            self.events.put(("scan_done", None))

    # --- LED counts ---
    def _resize(self, dev_name, zone_name, n):
        for _, d in self.controlled:
            if d.name != dev_name:
                continue
            for z in d.zones:
                if z.name == zone_name and len(z.leds) != n:
                    z.resize(n)
                    d.update()
                    d.set_custom_mode()

    def resize_zones(self, dev_name, sizes):
        try:
            with self.io:
                if not self.client:
                    return
                for zone_name, n in sizes.items():
                    self._resize(dev_name, zone_name, n)
                self.sent.clear()
                self._announce()
        except Exception as e:
            self.status("error", "st.scan_failed", error=e)

    # --- Rendering ---
    def render(self):
        """Send one frame. Returns whether anything is moving."""
        st = self._snapshot()
        now = time.monotonic()
        moving, unplugged = False, []
        with self.io:
            for i, (key, d) in enumerate(self.controlled):
                n = len(d.leds)
                if not n or key in st["disabled"]:
                    self.sent.pop(key, None)
                    continue
                fx = st["overrides"].get(key, st["global"])
                moving |= st["power"] and is_animated(fx)
                colors = compute_colors(fx, n, now, seed=i) if st["power"] else [(0, 0, 0)] * n
                last, at = self.sent.get(key, (None, 0))
                if colors == last and now - at < RESEND_SEC:
                    continue
                try:
                    d.set_colors([RGBColor(*c) for c in colors], fast=True)
                except OSError:
                    if not isinstance(d, AsusKeyboard):
                        raise
                    unplugged.append(d)
                self.sent[key] = (colors, now)
            if unplugged:
                for keyboard in unplugged:
                    keyboard.close()
                    self.keyboards.remove(keyboard)
                # It may still be connected but not answering; do not open it again for every frame
                self.keyboard_retry = now + KEYBOARD_RETRY_SEC
                self._prepare_devices()
                self._announce_connected()
        return moving

    def run(self):
        while self.running:
            if self.client is None:
                try:
                    self.connect()
                except Exception as e:
                    self._drop_client()
                    self.status("error", "st.connect_failed", error=e)
                    time.sleep(5)
                continue
            started = time.monotonic()
            try:
                if started - self.last_check > CHECK_DEVICES_SEC:
                    self._check_devices()
                moving = self.render()
            except Exception:
                if not self.running:
                    return
                self.status("busy", "st.lost")
                self._drop_client()
                continue
            # Still lighting only needs to notice new settings, so it can idle at 10 checks a second
            time.sleep(max(0.005, (1 / FPS if moving else 0.1) - (time.monotonic() - started)))

    def _drop_client(self):
        with self.io:
            client, self.client, self.controlled = self.client, None, []
            self.sent.clear()
            try:
                if client:
                    client.disconnect()
            except Exception:
                pass

    def stop(self):
        self.running = False
        if self.io.acquire(timeout=2):
            try:
                self._drop_client()
                for keyboard in self.keyboards:
                    keyboard.close()
            finally:
                self.io.release()
