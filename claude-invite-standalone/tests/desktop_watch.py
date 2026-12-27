"""Observe only window/process IDs and change counters during isolation tests."""
import ctypes
import os
import threading
from ctypes import wintypes


class DesktopWatch:
    def __enter__(self):
        self.samples = self.visible = self.focus = self.clipboard = self.cursor = 0
        self.stop = threading.Event()
        self.error = None
        if os.name == "nt":
            import psutil
            self.parent = psutil.Process()
            self.task = threading.Thread(target=self.observe, daemon=True)
            self.task.start()
        return self

    def observe(self):
        try:
            ui = ctypes.WinDLL("user32", use_last_error=True)
            ui.GetForegroundWindow.restype = wintypes.HWND
            ui.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            ui.IsWindowVisible.argtypes = [wintypes.HWND]
            callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def owner(window):
                pid = wintypes.DWORD()
                ui.GetWindowThreadProcessId(window, ctypes.byref(pid))
                return pid.value

            @callback
            def window(hwnd, _):
                if ui.IsWindowVisible(hwnd) and owner(hwnd) in pids:
                    self.visible += 1
                return True

            previous = None
            pids = set()
            while not self.stop.is_set():
                if self.samples % 5 == 0:
                    pids = {p.pid for p in self.parent.children(recursive=True)}
                if not ui.EnumWindows(window, 0):
                    raise ctypes.WinError()
                self.focus += int(owner(ui.GetForegroundWindow()) in pids)
                point = wintypes.POINT()
                if not ui.GetCursorPos(ctypes.byref(point)):
                    raise ctypes.WinError()
                current = (ui.GetClipboardSequenceNumber(), point.x, point.y)
                if previous:
                    self.clipboard += int(previous[0] != current[0])
                    self.cursor += int(previous[1:] != current[1:])
                previous = current
                self.samples += 1
                self.stop.wait(.04)
        except Exception as exc:
            self.error = exc

    def __exit__(self, *exc):
        self.stop.set()
        if os.name == "nt":
            self.task.join()
            if self.error:
                raise self.error
            print("Desktop samples", self.samples, "visible child windows", self.visible,
                  "child foreground", self.focus, "clipboard changes", self.clipboard,
                  "pointer changes", self.cursor)
            assert self.samples and not self.visible and not self.focus
