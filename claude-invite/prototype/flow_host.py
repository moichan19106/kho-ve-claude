"""Windows-only, offline Chrome host for the profile-lane prototype."""
import asyncio
from contextlib import asynccontextmanager, ExitStack
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import os
import re
import subprocess
import tempfile
import uuid

import psutil
from lane import Lane, claim
from x_reader import Reader

kernel = c.WinDLL("kernel32", use_last_error=True)
user = c.WinDLL("user32", use_last_error=True)
H, D, P = w.HANDLE, w.DWORD, w.LPVOID


def api(dll, name, result, *args):
    f = getattr(dll, name)
    f.argtypes = args
    f.restype = result
    return f


def checked(value):
    if not value:
        raise c.WinError(c.get_last_error())
    return value


class Startup(c.Structure):
    _fields_ = [
        ("cb", D), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR),
        ("geometry", D * 8), ("show", w.WORD), ("reserved_size", w.WORD),
        ("reserved_bytes", P), ("stdio", H * 3),
    ]


class Process(c.Structure):
    _fields_ = [("process", H), ("thread", H), ("pid", D), ("tid", D)]


class BasicLimits(c.Structure):
    _fields_ = [("times", c.c_int64 * 2), ("flags", D), ("working", c.c_size_t * 2),
                ("count", D), ("affinity", c.c_size_t), ("priority", D), ("scheduling", D)]


class Limits(c.Structure):
    _fields_ = [("basic", BasicLimits), ("io", c.c_uint64 * 6), ("memory", c.c_size_t * 4)]


create_desktop = api(user, "CreateDesktopW", H, w.LPCWSTR, P, P, D, D, P)
close_desktop = api(user, "CloseDesktop", w.BOOL, H)
open_input = api(user, "OpenInputDesktop", H, D, w.BOOL, D)
user_info = api(user, "GetUserObjectInformationW", w.BOOL, H, c.c_int, P, D, P)
close_handle = api(kernel, "CloseHandle", w.BOOL, H)
make_job = api(kernel, "CreateJobObjectW", H, P, P)
set_job = api(kernel, "SetInformationJobObject", w.BOOL, H, c.c_int, P, D)
assign = api(kernel, "AssignProcessToJobObject", w.BOOL, H, H)
spawn = api(kernel, "CreateProcessW", w.BOOL, w.LPCWSTR, w.LPWSTR, P, P, w.BOOL, D, P, P, P, P)
resume = api(kernel, "ResumeThread", D, H)
terminate = api(kernel, "TerminateProcess", w.BOOL, H, D)
wait = api(kernel, "WaitForSingleObject", D, H, D)
enum_proc = c.WINFUNCTYPE(w.BOOL, H, w.LPARAM)
enum_windows = api(user, "EnumDesktopWindows", w.BOOL, H, enum_proc, w.LPARAM)
owner = api(user, "GetWindowThreadProcessId", D, H, P)
visible = api(user, "IsWindowVisible", w.BOOL, H)


def desktop_name(handle):
    name = c.create_unicode_buffer(256)
    checked(user_info(handle, 2, name, c.sizeof(name), None))
    return name.value


def input_name():
    active = checked(open_input(0, False, 1))  # DESKTOP_READOBJECTS
    try:
        return desktop_name(active)
    finally:
        close_desktop(active)


def owns_window(desktop, pid):
    found = False

    @enum_proc
    def check(hwnd, _):
        nonlocal found
        proc = D()
        owner(hwnd, c.byref(proc))
        if proc.value == pid and visible(hwnd):
            found = True
        return True

    checked(enum_windows(desktop, check, 0))
    return found


def chrome_process(stack, profile, desktop):
    exe = Path(os.environ["ProgramFiles"]) / "Google/Chrome/Application/chrome.exe"
    if not exe.is_file():
        raise RuntimeError("chrome_missing")
    # No target, arguments, executable or real profile accepted from the caller.
    command = subprocess.list2cmdline([
        str(exe), "--user-data-dir=" + str(profile), "--no-first-run", "--no-default-browser-check",
        "--disable-extensions", "--disable-background-networking", "--disable-sync",
        "--disable-component-update", "--disable-notifications", "--mute-audio",
        "--remote-debugging-port=0", "--remote-debugging-address=127.0.0.1",
        "--host-resolver-rules=MAP * ~NOTFOUND", "--no-proxy-server",
        "--window-size=1100,800", "about:blank",
    ])
    # Keep the entire owned process tree tied to this test, including on failure.
    job = checked(make_job(None, None))
    limits = Limits()
    limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    try:
        checked(set_job(job, 9, c.byref(limits), c.sizeof(limits)))
        info, proc = Startup(), Process()
        info.cb = c.sizeof(info)
        info.desktop = desktop
        checked(spawn(str(exe), c.create_unicode_buffer(command), None, None, False,
                      4, None, None, c.byref(info), c.byref(proc)))  # CREATE_SUSPENDED
    except BaseException:
        close_handle(job)
        raise
    stack.callback(close_handle, proc.process)
    stack.callback(wait, proc.process, 5000)
    stack.callback(close_handle, job)
    try:
        checked(assign(job, proc.process))
        if resume(proc.thread) == 0xffffffff:
            raise c.WinError(c.get_last_error())
    except BaseException:
        terminate(proc.process, 1)
        raise
    finally:
        close_handle(proc.thread)
    return proc


async def endpoint(proc, profile, desktop, active):
    path = profile / "DevToolsActivePort"
    async with asyncio.timeout(20):
        while True:
            if wait(proc.process, 0) != 258:
                raise RuntimeError("owned_chrome_exited")
            if input_name() != active:
                raise RuntimeError("input_desktop_changed")
            if path.is_file() and owns_window(desktop, proc.pid):
                lines = path.read_text("ascii").splitlines()
                if len(lines) == 2:
                    port, route = lines
                    if not port.isdigit() or not re.fullmatch(r"/devtools/browser/[0-9a-f-]{36}", route):
                        raise RuntimeError("invalid_endpoint")
                    connections = psutil.Process(proc.pid).net_connections(kind="tcp")
                    if any(s.status == psutil.CONN_LISTEN and s.laddr == ("127.0.0.1", int(port))
                           for s in connections):
                        return "ws://127.0.0.1:" + port + route
            await asyncio.sleep(.12)


@asynccontextmanager
async def chrome_lab(playwright):
    """One disposable profile and one owned Chrome. Fail closed if isolation isn't available."""
    active = input_name()
    name = "KhoVeLab-" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="KhoVeLab-") as folder, ExitStack() as stack:
        desk = checked(create_desktop(name, None, None, 0, 0x01ff, None))
        stack.callback(close_desktop, desk)
        if desktop_name(desk) != name or input_name() != active or name == active:
            raise RuntimeError("desktop_not_isolated")
        profile = Path(folder)
        proc = chrome_process(stack, profile, name)
        url = await endpoint(proc, profile, desk, active)
        browser = await playwright.chromium.connect_over_cdp(url, timeout=7000)
        try:
            context, = browser.contexts
            page, = context.pages
            if page.url != "about:blank" or not owns_window(desk, proc.pid):
                raise RuntimeError("unexpected_page")
            # Every fixture must fulfill its own routes. All other requests fail.
            await context.route("**/*", lambda route: route.abort())
            yield page, proc.pid, profile
            if input_name() != active or not owns_window(desk, proc.pid):
                raise RuntimeError("desktop_ownership_changed")
        finally:
            if browser.is_connected():
                try:
                    async with asyncio.timeout(4):
                        session = await browser.new_browser_cdp_session()
                        await session.send("Browser.close")
                        await asyncio.to_thread(wait, proc.process, 2500)
                except Exception:
                    pass  # ExitStack closes this test's job object unconditionally.


@asynccontextmanager
async def local_session(playwright, directory, *, fixture, checkpoint, deadline, **reader_options):
    """Own the lock, one Chrome and one order loop for the lifetime of the experiment.

    A fixture is mandatory and unhandled traffic is blocked. The state directory
    must belong to the test, separate from both the X probe and the live database.
    """
    with claim(directory):
        if asyncio.get_running_loop().time() >= deadline:
            raise TimeoutError("deadline")
        async with chrome_lab(playwright) as (page, pid, profile):
            await page.route("**/*", fixture)
            reader = Reader(page, **reader_options)
            async with Lane(reader, directory, checkpoint, deadline=deadline) as lane:
                yield lane, pid, profile
