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


# Headless Chromium never reports minimized popups. Run the window-state
# assertions on a separate, non-interactive Windows desktop instead.
def isolated_test():
    import sys, uuid, tempfile, subprocess
    from pathlib import Path
    from ctypes import wintypes as wt
    ui=ctypes.WinDLL("user32",use_last_error=True)
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    ui.CreateDesktopW.restype=wt.HANDLE
    ui.GetThreadDesktop.restype=wt.HANDLE
    ui.GetUserObjectInformationW.argtypes=[wt.HANDLE,ctypes.c_int,wt.LPVOID,wt.DWORD,ctypes.POINTER(wt.DWORD)]
    if len(sys.argv)>1:
        name=ctypes.create_unicode_buffer(128)
        desktop=ui.GetThreadDesktop(kernel.GetCurrentThreadId())
        if (not ui.GetUserObjectInformationW(desktop,2,name,ctypes.sizeof(name),None)
                or name.value!=sys.argv[1] or not name.value.startswith("InviteTest-")):
            raise RuntimeError("Expected an isolated test desktop")
        return
    class Startup(ctypes.Structure):
        _fields_=[('cb',wt.DWORD),('reserved',wt.LPWSTR),('desktop',wt.LPWSTR),
                  ('title',wt.LPWSTR),('options',wt.DWORD*8),('show',wt.WORD*2),('reserved2',wt.LPVOID),
                  ('handles',wt.HANDLE*3)]
    class Process(ctypes.Structure):
        _fields_=[('process',wt.HANDLE),('thread',wt.HANDLE),('pid',wt.DWORD),('tid',wt.DWORD)]
    name='InviteTest-'+uuid.uuid4().hex
    desk=ui.CreateDesktopW(name,None,None,0,0x1ff,None)
    if not desk:raise ctypes.WinError(ctypes.get_last_error())
    try:
        si=Startup(cb=ctypes.sizeof(Startup),desktop=name)
        pi=Process()
        with tempfile.TemporaryDirectory() as tmp,DesktopWatch():
            output=Path(tmp)/'report.txt'
            args=[sys.executable,'-B','-X','utf8',str(Path(sys.argv[0]).resolve()),name,str(output)]
            line=ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
            if not kernel.CreateProcessW(None,line,None,None,False,subprocess.CREATE_NO_WINDOW,
                                         None,None,ctypes.byref(si),ctypes.byref(pi)):
                raise ctypes.WinError(ctypes.get_last_error())
            kernel.CloseHandle(wt.HANDLE(pi.thread))
            handle=wt.HANDLE(pi.process)
            kernel.WaitForSingleObject(handle,-1)
            code=wt.DWORD()
            kernel.GetExitCodeProcess(handle,ctypes.byref(code))
            kernel.CloseHandle(handle)
            if output.exists():print(output.read_text('utf8'))
            raise SystemExit(code.value)
    finally:ui.CloseDesktop(wt.HANDLE(desk))
