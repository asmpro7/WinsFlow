import os
import unittest
from unittest.mock import patch

from main import WinsFlow
from window_control import FLOW_EXECUTABLES, WindowsApi, close_all_windows


class FakeWindowsApi:
    def __init__(self):
        self.closed = []

    def windows(self):
        return range(1, 8)

    def is_visible(self, hwnd):
        return hwnd != 5

    def is_shell(self, hwnd):
        return hwnd == 6

    def executable(self, hwnd):
        return {
            1: "Flow.Launcher.exe",
            2: "flowlauncher.exe",
            3: "notepad.exe",
            4: None,
            7: "editor.exe",
        }.get(hwnd)

    def close(self, hwnd):
        self.closed.append(hwnd)


class WindowControlTests(unittest.TestCase):
    def test_close_skips_flow_shell_hidden_and_unknown_windows(self):
        api = FakeWindowsApi()
        close_all_windows(api)
        self.assertEqual(api.closed, [3, 7])

    def test_both_close_entry_points_use_protected_routine(self):
        plugin = WinsFlow.__new__(WinsFlow)
        with patch("main.close_all_windows") as close:
            self.assertEqual(plugin.query("close"), [])
            plugin.Close()
        self.assertEqual(close.call_count, 2)

    @unittest.skipUnless(os.name == "nt", "Win32 only")
    def test_win32_dry_run_preserves_flow(self):
        api = WindowsApi()
        flow_windows = {
            hwnd for hwnd in api.windows()
            if api.is_visible(hwnd) and api.executable(hwnd) in FLOW_EXECUTABLES
        }
        closed = []
        api.close = closed.append  # Never send messages to real windows in tests.
        close_all_windows(api)
        self.assertTrue(flow_windows.isdisjoint(closed))


if __name__ == "__main__":
    unittest.main()
