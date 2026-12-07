"""A small Windows notification-area (tray) icon, using only ctypes.

The icon lives on its own thread with its own message loop. It never touches Tk:
every click is reported through on_action(name), which must be thread safe.
"""
import ctypes
import threading
from ctypes import wintypes as w

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

WM_DESTROY, WM_CLOSE, WM_NULL, WM_TIMER = 0x0002, 0x0010, 0x0000, 0x0113
WM_LBUTTONUP, WM_RBUTTONUP = 0x0202, 0x0205
WM_TRAY = 0x8001
NIM_ADD, NIM_DELETE = 0, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
IMAGE_ICON, LR_LOADFROMFILE = 1, 0x10
SM_CXSMICON, SM_CYSMICON = 49, 50
TPM_RIGHTBUTTON, TPM_RETURNCMD, TPM_NONOTIFY = 0x2, 0x100, 0x80
MF_STRING, MF_SEPARATOR = 0, 0x800
MSGFLT_ALLOW = 1
IDI_APPLICATION = 32512


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", w.HINSTANCE), ("hIcon", w.HICON),
                ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH), ("lpszMenuName", w.LPCWSTR),
                ("lpszClassName", w.LPCWSTR)]


class NOTIFYICONDATA(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT),
                ("uCallbackMessage", w.UINT), ("hIcon", w.HICON), ("szTip", w.WCHAR * 128),
                ("dwState", w.DWORD), ("dwStateMask", w.DWORD), ("szInfo", w.WCHAR * 256),
                ("uVersion", w.UINT), ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
                ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", w.HICON)]


def _declare(fn, restype, *argtypes):
    fn.restype, fn.argtypes = restype, argtypes


_declare(kernel32.GetModuleHandleW, w.HMODULE, w.LPCWSTR)
_declare(user32.RegisterClassW, w.ATOM, ctypes.POINTER(WNDCLASS))
_declare(user32.CreateWindowExW, w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int,
         ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID)
_declare(user32.DefWindowProcW, LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
_declare(user32.DestroyWindow, w.BOOL, w.HWND)
_declare(user32.PostMessageW, w.BOOL, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
_declare(user32.PostQuitMessage, None, ctypes.c_int)
_declare(user32.GetMessageW, ctypes.c_int, ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT)
_declare(user32.DispatchMessageW, LRESULT, ctypes.POINTER(w.MSG))
_declare(user32.RegisterWindowMessageW, w.UINT, w.LPCWSTR)
_declare(user32.ChangeWindowMessageFilterEx, w.BOOL, w.HWND, w.UINT, w.DWORD, w.LPVOID)
_declare(user32.LoadImageW, w.HANDLE, w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT)
_declare(user32.LoadIconW, w.HICON, w.HINSTANCE, w.LPVOID)
_declare(user32.GetSystemMetrics, ctypes.c_int, ctypes.c_int)
_declare(user32.SetTimer, ctypes.c_size_t, w.HWND, ctypes.c_size_t, w.UINT, w.LPVOID)
_declare(user32.KillTimer, w.BOOL, w.HWND, ctypes.c_size_t)
_declare(user32.CreatePopupMenu, w.HMENU)
_declare(user32.AppendMenuW, w.BOOL, w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR)
_declare(user32.TrackPopupMenu, ctypes.c_int, w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.LPVOID)
_declare(user32.DestroyMenu, w.BOOL, w.HMENU)
_declare(user32.SetForegroundWindow, w.BOOL, w.HWND)
_declare(user32.GetCursorPos, w.BOOL, ctypes.POINTER(w.POINT))
_declare(shell32.Shell_NotifyIconW, w.BOOL, w.DWORD, ctypes.POINTER(NOTIFYICONDATA))


class TrayIcon(threading.Thread):
    """menu() returns [(action, label) or None for a separator] each time the menu opens."""

    def __init__(self, icon_path, tooltip, menu, on_action):
        super().__init__(daemon=True)
        self.icon_path, self.tooltip = icon_path, tooltip
        self.menu, self.on_action = menu, on_action
        self.hwnd = None
        self.visible = False  # True once Windows has accepted the icon

    def run(self):
        self._proc = WNDPROC(self._window_proc)  # keep a reference, or it is garbage collected
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASS(lpfnWndProc=self._proc, hInstance=hinst, lpszClassName="RGBHubTray")
        user32.RegisterClassW(ctypes.byref(wc))
        self._taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
        self.hwnd = user32.CreateWindowExW(0, "RGBHubTray", "RGB Hub tray", 0, 0, 0, 0, 0, None, None, hinst, None)
        if not self.hwnd:
            return
        # RGB Hub may run elevated; Explorer does not, so its messages must be let through
        for msg in (self._taskbar_created, WM_TRAY):
            user32.ChangeWindowMessageFilterEx(self.hwnd, msg, MSGFLT_ALLOW, None)
        icon = user32.LoadImageW(None, self.icon_path, IMAGE_ICON, user32.GetSystemMetrics(SM_CXSMICON),
                                 user32.GetSystemMetrics(SM_CYSMICON), LR_LOADFROMFILE)
        self._data = NOTIFYICONDATA(cbSize=ctypes.sizeof(NOTIFYICONDATA), hWnd=self.hwnd, uID=1,
                                    uFlags=NIF_MESSAGE | NIF_ICON | NIF_TIP, uCallbackMessage=WM_TRAY,
                                    hIcon=icon or user32.LoadIconW(None, IDI_APPLICATION), szTip=self.tooltip)
        self._add()
        msg = w.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.DispatchMessageW(ctypes.byref(msg))

    def _add(self):
        self.visible = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(self._data)))
        if not self.visible:  # right after logon the taskbar may not be ready yet
            user32.SetTimer(self.hwnd, 1, 3000, None)

    def _window_proc(self, hwnd, msg, wparam, lparam):
        if msg == WM_TRAY:
            if lparam == WM_LBUTTONUP:
                self.on_action("show")
            elif lparam == WM_RBUTTONUP:
                self._popup()
            return 0
        if msg == WM_TIMER:
            user32.KillTimer(hwnd, 1)
            if not self.visible:
                self._add()
            return 0
        if msg == WM_CLOSE:
            user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_DESTROY:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._data))
            self.visible = False
            user32.PostQuitMessage(0)
            return 0
        if msg == self._taskbar_created and self.hwnd:  # Explorer restarted
            self._add()
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _popup(self):
        items = self.menu()
        handle = user32.CreatePopupMenu()
        for i, item in enumerate(items, 1):
            if item is None:
                user32.AppendMenuW(handle, MF_SEPARATOR, 0, None)
            else:
                user32.AppendMenuW(handle, MF_STRING, i, item[1])
        pt = w.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)  # otherwise the menu stays open when clicking elsewhere
        chosen = user32.TrackPopupMenu(handle, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY, pt.x, pt.y, 0, self.hwnd, None)
        user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(handle)
        if chosen:
            self.on_action(items[chosen - 1][0])

    def stop(self):
        if self.hwnd:
            user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)
            self.join(timeout=2)
