"""Owned Chrome processes. Only explicit user verification uses the input desktop."""
import asyncio
from contextlib import asynccontextmanager, ExitStack
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import os
import re
import subprocess
import tempfile
import time
import uuid

import psutil
from lane import Lane, claim
from x_reader import Reader, Stopped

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

    # On a reused profile the previous DevToolsActivePort may predate the
    # first HWND. An empty desktop returns zero with no Win32 error.
    c.set_last_error(0)
    if not enum_windows(desktop, check, 0) and c.get_last_error():
        raise c.WinError(c.get_last_error())
    return found


def require_free_profile(profile):
    """Prevent Chrome forwarding a new tab to a manual login window."""
    target = os.path.normcase(os.path.realpath(profile))
    for proc in psutil.process_iter(["name"]):
        if (proc.info["name"] or "").lower() != "chrome.exe":
            continue
        try:
            args = proc.cmdline()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        for i, arg in enumerate(args):
            flag, sep, value = arg.partition("=")
            if flag.lower() != "--user-data-dir":
                continue
            if not sep and i+1 < len(args):
                value = args[i+1]
            if value and os.path.normcase(os.path.realpath(value.strip('"'))) == target:
                raise Stopped("profile_in_use")


def wait_profile_release(profile):
    """Chrome helpers can outlive the main PID briefly after the Job handle closes."""
    end = time.monotonic() + 2.5
    while True:
        try:
            return require_free_profile(profile)
        except Stopped:
            if time.monotonic() >= end:
                # Keep any genuinely busy profile off limits on the next launch.
                return
            time.sleep(.08)


def chrome_process(stack, profile, desktop, offline, *, incognito=False):
    exe = Path(os.environ["ProgramFiles"]) / "Google/Chrome/Application/chrome.exe"
    if not exe.is_file():
        raise RuntimeError("chrome_missing")
    # Always bootstrap with a blank tab and validate process ownership before directing it.
    command = subprocess.list2cmdline([
        str(exe), "--user-data-dir=" + str(profile), "--no-first-run", "--no-default-browser-check",
        *(["--incognito", "--new-window"] if incognito else []),
        "--disable-extensions", "--disable-background-networking", "--disable-sync",
        "--disable-component-update", "--disable-notifications", "--mute-audio",
        "--remote-debugging-port=0", "--remote-debugging-address=127.0.0.1",
        *(["--host-resolver-rules=MAP * ~NOTFOUND", "--no-proxy-server"] if offline else []),
        "--window-size=1100,800", "about:blank",
    ])
    return spawn_owned(stack, exe, command, desktop)


def spawn_owned(stack, exe, command, desktop):
    # Keep the entire owned process tree tied to the worker, including on failure.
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
                try:
                    lines = path.read_text("ascii").splitlines()
                except (FileNotFoundError,PermissionError):
                    lines = []
                if len(lines) == 2:
                    port, route = lines
                    if not port.isdigit() or not re.fullmatch(r"/devtools/browser/[0-9a-f-]{36}", route):
                        raise RuntimeError("invalid_endpoint")
                    connections = psutil.Process(proc.pid).net_connections(kind="tcp")
                    if any(s.status == psutil.CONN_LISTEN and s.laddr == ("127.0.0.1", int(port))
                           for s in connections):
                        return "ws://127.0.0.1:" + port + route
            await asyncio.sleep(.12)


def chrome_lab(playwright, managed=None):
    """Only the X reader owns the persistent Chrome-X profile."""
    return _owned_chrome(playwright, managed, offline=managed is None)


@asynccontextmanager
async def incognito_window(playwright, *, offline, interactive=False):
    """One native Incognito window per ticket. Never create a second tab for the URL."""
    async with _owned_chrome(playwright, None, offline=offline, incognito=True,
                             interactive=interactive) as (page, _, __):
        yield page


@asynccontextmanager
async def _owned_chrome(playwright, managed, *, offline, incognito=False, interactive=False):
    if (managed is not None and incognito) or (interactive and not incognito):
        raise ValueError("invalid_chrome_mode")
    active = input_name()
    name = active if interactive else "KhoVeLab-" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="KhoVeLab-") as folder, ExitStack() as stack:
        desk = checked(open_input(0, False, 1) if interactive else
                       create_desktop(name, None, None, 0, 0x01ff, None))
        stack.callback(close_desktop, desk)
        if desktop_name(desk) != name or input_name() != active or (not interactive and name == active):
            raise RuntimeError("desktop_not_isolated")
        profile = Path(folder) if managed is None else managed / "Chrome-X"
        if profile.is_symlink() or profile.is_junction():
            raise RuntimeError("unsafe_profile")
        if managed is not None:
            require_free_profile(profile)
            stack.callback(wait_profile_release, profile)
        profile.mkdir(exist_ok=True,parents=True)
        proc = chrome_process(stack, profile, name, offline, incognito=incognito)
        url = await endpoint(proc, profile, desk, active)
        browser = await playwright.chromium.connect_over_cdp(url, timeout=7000)
        try:
            context, = browser.contexts
            page, = context.pages
            if page.url != "about:blank" or not owns_window(desk, proc.pid):
                raise RuntimeError("unexpected_page")
            if incognito:
                # Policy can disable Incognito even when the switch was supplied.
                # Confirm Chrome's own private new-tab page before sending any URL.
                await page.goto("chrome://newtab/", wait_until="domcontentloaded", timeout=5000)
                if not await page.locator("#incognitothemecss").count():
                    raise RuntimeError("incognito_unavailable")
                await page.goto("about:blank", wait_until="commit", timeout=5000)
                control = await context.new_cdp_session(page)
                await control.send("Page.setDownloadBehavior", {"behavior": "deny"})
            # Every fixture must fulfill its own routes. All other requests fail.
            if offline:
                await context.route("**/*", lambda route: route.abort())
            yield page, proc.pid, profile
            # Closing the only Incognito tab also destroys its window. In that
            # case the verifier has already recorded an interrupted check.
            closed = incognito and page.is_closed()
            if not interactive and (input_name() != active or (not closed and not owns_window(desk, proc.pid))):
                raise RuntimeError("desktop_ownership_changed")
        finally:
            if browser.is_connected():
                try:
                    async with asyncio.timeout(4):
                        session = await browser.new_browser_cdp_session()
                        await session.send("Browser.close")
                        await asyncio.to_thread(wait, proc.process, 2500)
                except Exception:
                    pass  # ExitStack closes the job object unconditionally.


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
