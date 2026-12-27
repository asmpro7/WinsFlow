"""Close visible application windows without closing Flow Launcher."""

import ctypes
import ntpath
from ctypes import wintypes


FLOW_EXECUTABLES = {"flow.launcher.exe", "flowlauncher.exe"}
SHELL_WINDOW_CLASSES = {"progman", "workerw", "shell_traywnd", "shell_secondarytraywnd"}
WM_CLOSE = 0x0010
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class WindowsApi:
    """The small subset of Win32 used by the close action."""

    def __init__(self):
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.enum_callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        self.user32.EnumWindows.argtypes = [self.enum_callback, wintypes.LPARAM]
        self.user32.EnumWindows.restype = wintypes.BOOL
        self.user32.IsWindowVisible.argtypes = [wintypes.HWND]
        self.user32.IsWindowVisible.restype = wintypes.BOOL
        self.user32.GetShellWindow.argtypes = []
        self.user32.GetShellWindow.restype = wintypes.HWND
        self.user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.user32.GetClassNameW.restype = ctypes.c_int
        self.user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        self.user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self.user32.PostMessageW.restype = wintypes.BOOL
        self.kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel32.OpenProcess.restype = wintypes.HANDLE
        self.kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        self.kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        self.kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self.kernel32.CloseHandle.restype = wintypes.BOOL

    def windows(self):
        handles = []

        @self.enum_callback
        def collect(hwnd, _):
            handles.append(hwnd)
            return True

        if not self.user32.EnumWindows(collect, 0):
            raise ctypes.WinError(ctypes.get_last_error())
        return handles

    def is_visible(self, hwnd):
        return bool(self.user32.IsWindowVisible(hwnd))

    def is_shell(self, hwnd):
        if hwnd == self.user32.GetShellWindow():
            return True
        name = ctypes.create_unicode_buffer(256)
        self.user32.GetClassNameW(hwnd, name, len(name))
        return name.value.casefold() in SHELL_WINDOW_CLASSES

    def executable(self, hwnd):
        pid = wintypes.DWORD()
        if not self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)) or not pid.value:
            return None
        process = self.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not process:
            return None
        try:
            size = wintypes.DWORD(32768)
            path = ctypes.create_unicode_buffer(size.value)
            if not self.kernel32.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size)):
                return None
            return ntpath.basename(path.value).casefold()
        finally:
            self.kernel32.CloseHandle(process)

    def close(self, hwnd):
        return bool(self.user32.PostMessageW(hwnd, WM_CLOSE, 0, 0))


def close_all_windows(api=None):
    """Request closure of visible windows, skipping Flow and unknown processes."""
    if api is None:
        api = WindowsApi()
    for hwnd in api.windows():
        if not api.is_visible(hwnd) or api.is_shell(hwnd):
            continue
        executable = api.executable(hwnd)
        # If the process cannot be identified, avoid closing a protected window.
        if not executable or executable.casefold() in FLOW_EXECUTABLES:
            continue
        api.close(hwnd)
