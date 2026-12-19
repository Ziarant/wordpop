"""A dependency-free Windows notification-area icon built with ctypes."""

from __future__ import annotations

import ctypes
import os
import queue
import threading
from ctypes import wintypes
from typing import Callable, Optional

from ..paths import asset_file


LRESULT = ctypes.c_ssize_t
HANDLE = wintypes.HANDLE
HWND = wintypes.HWND
UINT = wintypes.UINT
WPARAM = wintypes.WPARAM
LPARAM = wintypes.LPARAM
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, HWND, UINT, WPARAM, LPARAM)


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", HWND),
        ("uID", UINT),
        ("uFlags", UINT),
        ("uCallbackMessage", UINT),
        ("hIcon", HANDLE),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", HANDLE),
    ]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", HANDLE),
        ("hIcon", HANDLE),
        ("hCursor", HANDLE),
        ("hbrBackground", HANDLE),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class TrayIcon:
    """Run a native tray icon on a background message-loop thread."""

    WM_APP = 0x8000
    WM_TRAY = WM_APP + 1
    WM_COMMAND_NEXT = 1001
    WM_COMMAND_SETTINGS = 1002
    WM_COMMAND_PAUSE = 1003
    WM_COMMAND_QUIT = 1004
    NIM_ADD = 0
    NIM_DELETE = 2
    NIF_MESSAGE = 0x00000001
    NIF_ICON = 0x00000002
    NIF_TIP = 0x00000004
    IMAGE_ICON = 1
    LR_LOADFROMFILE = 0x0010
    LR_DEFAULTCOLOR = 0x0000
    IDI_APPLICATION = 32512
    MF_STRING = 0x00000000
    MF_SEPARATOR = 0x00000800
    TPM_RIGHTBUTTON = 0x0002
    TPM_RETURNCMD = 0x0100
    WM_NULL = 0x0000
    WM_DESTROY = 0x0002
    WM_CLOSE = 0x0010
    WM_LBUTTONUP = 0x0202
    WM_LBUTTONDBLCLK = 0x0203
    WM_RBUTTONUP = 0x0205
    WM_CONTEXTMENU = 0x007B

    def __init__(
        self,
        commands: "queue.Queue[str]",
        is_paused: Callable[[], bool],
        title: str = "WordPop · 弹窗背单词",
    ) -> None:
        self.commands = commands
        self.is_paused = is_paused
        self.title = title
        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self._hwnd: Optional[int] = None
        self._class_name = f"WordPopTrayWindow_{os.getpid()}"
        self._user32 = None
        self._shell32 = None
        self._nid: Optional[NOTIFYICONDATAW] = None
        self._icon_handle: Optional[int] = None
        self._icon_loaded_from_file = False
        self._wndproc_ref = None
        self._taskbar_created = 0
        self.started = False

    def start(self) -> bool:
        if os.name != "nt":
            return False
        self._thread = threading.Thread(target=self._run, name="WordPopTray", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=3.0)
        return bool(self.started)

    def stop(self) -> None:
        hwnd = self._hwnd
        if hwnd and self._user32:
            try:
                self._user32.PostMessageW(hwnd, self.WM_CLOSE, 0, 0)
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    # -- message-loop thread ------------------------------------------------

    def _run(self) -> None:
        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32
        kernel32 = ctypes.windll.kernel32
        self._user32 = user32
        self._shell32 = shell32

        user32.DefWindowProcW.argtypes = [HWND, UINT, WPARAM, LPARAM]
        user32.DefWindowProcW.restype = LRESULT
        user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
        user32.RegisterClassW.restype = wintypes.ATOM
        user32.CreateWindowExW.argtypes = [
            wintypes.DWORD,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            wintypes.DWORD,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            HWND,
            HANDLE,
            HANDLE,
            ctypes.c_void_p,
        ]
        user32.CreateWindowExW.restype = HWND
        user32.DestroyWindow.argtypes = [HWND]
        user32.DestroyWindow.restype = wintypes.BOOL
        user32.DefWindowProcW.argtypes = [HWND, UINT, WPARAM, LPARAM]
        user32.LoadImageW.argtypes = [
            HANDLE,
            wintypes.LPCWSTR,
            UINT,
            ctypes.c_int,
            ctypes.c_int,
            UINT,
        ]
        user32.LoadImageW.restype = HANDLE
        user32.LoadIconW.argtypes = [HANDLE, ctypes.c_void_p]
        user32.LoadIconW.restype = HANDLE
        user32.DestroyIcon.argtypes = [HANDLE]
        user32.DestroyIcon.restype = wintypes.BOOL
        user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
        user32.RegisterWindowMessageW.restype = UINT
        user32.CreatePopupMenu.restype = HANDLE
        user32.AppendMenuW.argtypes = [HANDLE, UINT, ctypes.c_size_t, wintypes.LPCWSTR]
        user32.AppendMenuW.restype = wintypes.BOOL
        user32.TrackPopupMenu.argtypes = [
            HANDLE,
            UINT,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            HWND,
            ctypes.c_void_p,
        ]
        user32.TrackPopupMenu.restype = wintypes.BOOL
        user32.DestroyMenu.argtypes = [HANDLE]
        user32.SetForegroundWindow.argtypes = [HWND]
        user32.PostMessageW.argtypes = [HWND, UINT, WPARAM, LPARAM]
        user32.GetMessageW.argtypes = [
            ctypes.POINTER(wintypes.MSG),
            HWND,
            UINT,
            UINT,
        ]
        user32.GetMessageW.restype = wintypes.BOOL
        user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
        user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
        user32.DispatchMessageW.restype = LRESULT
        user32.GetCursorPos.argtypes = [ctypes.c_void_p]
        user32.SetWindowLongPtrW.restype = ctypes.c_void_p
        shell32.Shell_NotifyIconW.argtypes = [
            wintypes.DWORD,
            ctypes.POINTER(NOTIFYICONDATAW),
        ]
        shell32.Shell_NotifyIconW.restype = wintypes.BOOL
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = HANDLE

        hinstance = kernel32.GetModuleHandleW(None)
        self._taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")

        icon_hinstance = None
        icon_handle = None
        icon_path = asset_file("wordpop.ico")
        if icon_path.exists():
            icon_handle = user32.LoadImageW(
                None,
                str(icon_path),
                self.IMAGE_ICON,
                0,
                0,
                self.LR_LOADFROMFILE | self.LR_DEFAULTCOLOR,
            )
            if icon_handle:
                self._icon_loaded_from_file = True
        if not icon_handle:
            icon_handle = user32.LoadIconW(None, ctypes.c_void_p(self.IDI_APPLICATION))
        self._icon_handle = icon_handle

        def wndproc(hwnd, message, wparam, lparam):
            if message == self.WM_TRAY:
                event = int(lparam) & 0xFFFF
                if event in (self.WM_RBUTTONUP, self.WM_CONTEXTMENU):
                    self._show_menu(hwnd)
                elif event in (self.WM_LBUTTONUP, self.WM_LBUTTONDBLCLK):
                    self.commands.put("quiz")
                return 0
            if message == self._taskbar_created and self._nid is not None:
                shell32.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(self._nid))
                return 0
            if message == self.WM_CLOSE:
                user32.DestroyWindow(hwnd)
                return 0
            if message == self.WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, message, wparam, lparam)

        self._wndproc_ref = WNDPROC(wndproc)
        window_class = WNDCLASSW()
        window_class.style = 0
        window_class.lpfnWndProc = self._wndproc_ref
        window_class.cbClsExtra = 0
        window_class.cbWndExtra = 0
        window_class.hInstance = hinstance
        window_class.hIcon = icon_handle
        window_class.hCursor = None
        window_class.hbrBackground = None
        window_class.lpszMenuName = None
        window_class.lpszClassName = self._class_name
        atom = user32.RegisterClassW(ctypes.byref(window_class))
        if not atom:
            self._ready.set()
            return

        hwnd = user32.CreateWindowExW(
            0,
            self._class_name,
            "WordPop",
            0,
            0,
            0,
            0,
            0,
            None,
            None,
            hinstance,
            None,
        )
        if not hwnd:
            self._ready.set()
            return
        self._hwnd = int(hwnd)

        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = hwnd
        nid.uID = 1
        nid.uFlags = self.NIF_MESSAGE | self.NIF_ICON | self.NIF_TIP
        nid.uCallbackMessage = self.WM_TRAY
        nid.hIcon = icon_handle
        nid.szTip = self.title[:127]
        self._nid = nid
        added = bool(shell32.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(nid)))
        self.started = added
        self._ready.set()
        if not added:
            # Shell_NotifyIconW fails when no taskbar is reachable (for example
            # on a secondary desktop or before Explorer is ready).  Clean up
            # synchronously so a later start() attempt has no stale window.
            self._hwnd = None
            self._nid = None
            try:
                user32.DestroyWindow(hwnd)
            except Exception:
                pass
            if icon_handle and self._icon_loaded_from_file:
                try:
                    user32.DestroyIcon(icon_handle)
                except Exception:
                    pass
            self._icon_handle = None
            return

        try:
            message = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))
        finally:
            try:
                shell32.Shell_NotifyIconW(self.NIM_DELETE, ctypes.byref(nid))
            except Exception:
                pass
            if icon_handle and self._icon_loaded_from_file:
                try:
                    user32.DestroyIcon(icon_handle)
                except Exception:
                    pass
            self._hwnd = None
            self.started = False

    def _show_menu(self, hwnd: int) -> None:
        user32 = self._user32
        if not user32:
            return
        menu = user32.CreatePopupMenu()
        if not menu:
            return
        try:
            user32.AppendMenuW(menu, self.MF_STRING, self.WM_COMMAND_NEXT, "立即背一组")
            user32.AppendMenuW(menu, self.MF_STRING, self.WM_COMMAND_SETTINGS, "设置…")
            pause_text = "继续提醒" if self.is_paused() else "暂停提醒"
            user32.AppendMenuW(menu, self.MF_STRING, self.WM_COMMAND_PAUSE, pause_text)
            user32.AppendMenuW(menu, self.MF_SEPARATOR, 0, None)
            user32.AppendMenuW(menu, self.MF_STRING, self.WM_COMMAND_QUIT, "退出 WordPop")
            point = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(point))
            user32.SetForegroundWindow(hwnd)
            selected = int(
                user32.TrackPopupMenu(
                    menu,
                    self.TPM_RIGHTBUTTON | self.TPM_RETURNCMD,
                    point.x,
                    point.y,
                    0,
                    hwnd,
                    None,
                )
            )
            user32.PostMessageW(hwnd, self.WM_NULL, 0, 0)
        finally:
            user32.DestroyMenu(menu)
        commands = {
            self.WM_COMMAND_NEXT: "quiz",
            self.WM_COMMAND_SETTINGS: "settings",
            self.WM_COMMAND_PAUSE: "pause",
            self.WM_COMMAND_QUIT: "quit",
        }
        if selected in commands:
            self.commands.put(commands[selected])
