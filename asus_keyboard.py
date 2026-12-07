"""Lighting for the ASUS ROG Azoth X keyboard, which OpenRGB 1.1 does not support.

The packet format comes from G-Helper (https://github.com/seerge/g-helper, GPL-3.0). The whole keyboard
has one color at a time: an Azoth X with firmware "25 00 01" refuses the per-key command (C0 81).
The color is never saved (that would be 50 55), so nothing is written to the keyboard's memory.
"""
import ctypes
import types
from ctypes import wintypes as w

# (vendor, product) -> name. The lighting interface is mi_01, vendor usage page FF00.
MODELS = {
    (0x0B05, 0x1C24): "ASUS ROG Azoth X",
    (0x0B05, 0x1C25): "ASUS ROG Azoth X (Wireless)",
}

hid = ctypes.WinDLL("hid")
setupapi = ctypes.WinDLL("setupapi")
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

INVALID_HANDLE = ctypes.c_void_p(-1).value
DIGCF_PRESENT, DIGCF_DEVICEINTERFACE = 0x02, 0x10
GENERIC_READ_WRITE, FILE_SHARE_READ_WRITE, OPEN_EXISTING = 0xC0000000, 3, 3
FILE_FLAG_OVERLAPPED, WAIT_OBJECT_0, ERROR_IO_PENDING = 0x40000000, 0, 997
WRITE_TIMEOUT_MS = 500


class InterfaceData(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("guid", ctypes.c_byte * 16), ("flags", w.DWORD), ("reserved", ctypes.c_size_t)]


class Caps(ctypes.Structure):
    _fields_ = [("usage", w.USHORT), ("usage_page", w.USHORT), ("input_length", w.USHORT),
                ("output_length", w.USHORT), ("rest", w.USHORT * 28)]


class Overlapped(ctypes.Structure):
    _fields_ = [("internal", ctypes.c_size_t), ("internal_high", ctypes.c_size_t), ("offset", w.DWORD),
                ("offset_high", w.DWORD), ("event", w.HANDLE)]


def _declare(fn, restype, *argtypes):
    fn.restype, fn.argtypes = restype, argtypes


_P = ctypes.c_void_p
_declare(setupapi.SetupDiGetClassDevsW, w.HANDLE, _P, w.LPCWSTR, w.HWND, w.DWORD)
_declare(setupapi.SetupDiEnumDeviceInterfaces, w.BOOL, w.HANDLE, _P, _P, w.DWORD, _P)
_declare(setupapi.SetupDiGetDeviceInterfaceDetailW, w.BOOL, w.HANDLE, _P, _P, w.DWORD, _P, _P)
_declare(setupapi.SetupDiDestroyDeviceInfoList, w.BOOL, w.HANDLE)
_declare(hid.HidD_GetHidGuid, None, _P)
_declare(hid.HidD_GetPreparsedData, w.BOOLEAN, w.HANDLE, _P)
_declare(hid.HidD_FreePreparsedData, w.BOOLEAN, _P)
_declare(hid.HidP_GetCaps, w.LONG, _P, _P)
_declare(kernel32.CreateFileW, w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD, _P, w.DWORD, w.DWORD, w.HANDLE)
_declare(kernel32.CreateEventW, w.HANDLE, _P, w.BOOL, w.BOOL, w.LPCWSTR)
_declare(kernel32.WriteFile, w.BOOL, w.HANDLE, _P, w.DWORD, _P, _P)
_declare(kernel32.WaitForSingleObject, w.DWORD, w.HANDLE, w.DWORD)
_declare(kernel32.GetOverlappedResult, w.BOOL, w.HANDLE, _P, _P, w.BOOL)
_declare(kernel32.CancelIoEx, w.BOOL, w.HANDLE, _P)
_declare(kernel32.CloseHandle, w.BOOL, w.HANDLE)


def hid_paths():
    """Device paths of all HID interfaces that are connected, in lower case."""
    guid = (ctypes.c_byte * 16)()
    hid.HidD_GetHidGuid(guid)
    devices = setupapi.SetupDiGetClassDevsW(guid, None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    paths, index = [], 0
    item = InterfaceData(cbSize=ctypes.sizeof(InterfaceData))
    while setupapi.SetupDiEnumDeviceInterfaces(devices, None, guid, index, ctypes.byref(item)):
        index += 1
        detail = ctypes.create_string_buffer(2048)
        ctypes.cast(detail, ctypes.POINTER(w.DWORD))[0] = 8  # size of the fixed part on 64-bit Windows
        if setupapi.SetupDiGetDeviceInterfaceDetailW(devices, ctypes.byref(item), detail, len(detail), None, None):
            paths.append(ctypes.wstring_at(ctypes.addressof(detail) + 4).lower())
    setupapi.SetupDiDestroyDeviceInfoList(devices)
    return paths


def color_packet(red, green, blue):
    """51 2C, effect 0 (static), 0, speed, brightness %, color mode, direction, 2, red, green, blue.
    The first byte is the report number. Black would mean "random color", so it becomes brightness 0."""
    dark = not (red or green or blue)
    color = (255, 255, 255) if dark else (red, green, blue)
    return bytes((0, 0x51, 0x2C, 0, 0, 30, 0 if dark else 100, 0, 0, 2, *color)).ljust(65, b"\0")


class AsusKeyboard:
    """Has the parts of an openrgb-python device that Engine uses."""
    type = types.SimpleNamespace(name="KEYBOARD")
    zones = ()
    data = types.SimpleNamespace(zones=())
    leds = (None,)  # one color for all keys

    def __init__(self, name, path, handle):
        self.name, self.path, self._handle = name, path, handle
        self._event = kernel32.CreateEventW(None, True, False, None)

    def set_custom_mode(self):
        pass  # every color packet already selects the static effect

    def set_colors(self, colors, fast=True):
        self._write(color_packet(colors[0].red, colors[0].green, colors[0].blue))

    def _write(self, packet):
        if not self._handle:
            raise OSError("keyboard is closed")
        io, written = Overlapped(event=self._event), w.DWORD()
        if kernel32.WriteFile(self._handle, packet, len(packet), None, ctypes.byref(io)):
            return
        if ctypes.get_last_error() != ERROR_IO_PENDING:
            raise ctypes.WinError(ctypes.get_last_error())
        done = kernel32.WaitForSingleObject(self._event, WRITE_TIMEOUT_MS) == WAIT_OBJECT_0
        if not done:
            kernel32.CancelIoEx(self._handle, ctypes.byref(io))
        # Also waits for a cancelled write, so that Windows is finished with our memory
        if not kernel32.GetOverlappedResult(self._handle, ctypes.byref(io), ctypes.byref(written), True) or not done:
            raise OSError("keyboard did not accept the colors")

    def close(self):
        if self._handle:
            kernel32.CloseHandle(self._handle)
            kernel32.CloseHandle(self._event)
            self._handle = None


def _open(path):
    """Handle of the lighting interface, or None when this is another interface of the keyboard."""
    handle = kernel32.CreateFileW(path, GENERIC_READ_WRITE, FILE_SHARE_READ_WRITE, None, OPEN_EXISTING,
                                  FILE_FLAG_OVERLAPPED, None)
    if handle in (None, INVALID_HANDLE):
        return None
    parsed, caps = _P(), Caps()
    if hid.HidD_GetPreparsedData(handle, ctypes.byref(parsed)):
        hid.HidP_GetCaps(parsed, ctypes.byref(caps))
        hid.HidD_FreePreparsedData(parsed)
    if caps.usage_page == 0xFF00 and caps.output_length == 65:
        return handle
    kernel32.CloseHandle(handle)
    return None


def find_keyboards(known_paths=()):
    """Open supported keyboards that are not in known_paths."""
    found = []
    for path in hid_paths():
        for (vendor, product), name in MODELS.items():
            if f"vid_{vendor:04x}&pid_{product:04x}&mi_01" in path and path not in known_paths:
                handle = _open(path)
                if handle:
                    found.append(AsusKeyboard(name, path, handle))
    return found
