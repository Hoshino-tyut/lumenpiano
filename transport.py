"""T88 Agent Light transport, MIT (see LICENSE)."""
from __future__ import annotations

import ctypes
import os
import threading
import time
from ctypes import wintypes

VID, PID, USAGE_PAGE = 0x0C45, 0x8006, 0xFF13
REPORT_LEN = 65
IOCTL_HID_GET_FEATURE = 0x000B0192

GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
FILE_SHARE_READ, FILE_SHARE_WRITE = 1, 2
OPEN_EXISTING = 3

HB_INTERVAL = 0.078
POLL_INTERVAL = 0.125
STEP_DELAY = 0.031
DATA_DELAY = 0.047
WARMUP = 0.6

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateFileW.restype = wintypes.HANDLE
_k32.CreateFileW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.LPVOID,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HANDLE,
]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.DeviceIoControl.restype = wintypes.BOOL
_k32.DeviceIoControl.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPVOID,
    wintypes.DWORD,
    wintypes.LPVOID,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    wintypes.LPVOID,
]

_hid = ctypes.WinDLL("hid", use_last_error=True)
_hid.HidD_SetFeature.restype = wintypes.BOOLEAN
_hid.HidD_SetFeature.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.ULONG]


def frame(b1: int = 0, b2: int = 0, extra: dict | None = None) -> bytes:
    f = bytearray(REPORT_LEN)
    f[0] = 0x00
    f[1] = b1
    f[2] = b2
    for i, v in (extra or {}).items():
        f[i] = v
    return bytes(f)


HB_A = frame(0x04, 0x02)
HB_B = frame(0x04, 0xF5, {9: 0x09})


def device_path() -> str:
    import hid

    paths = [d["path"] for d in hid.enumerate(VID, PID)
             if d["usage_page"] == USAGE_PAGE and d["usage"] == 1
             and d["interface_number"] == 2 and d["product_string"] == "T88-USB"]
    if len(paths) != 1:
        raise RuntimeError("请连接一把有线 T88")
    return os.fsdecode(paths[0])


class Device:
    """一个打开的灯控接口。USB feature reports"""

    def __init__(self, path: str | None = None, *, background=True):
        self.background = background
        self.path = path or device_path()
        self.handle = None
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._io_lock = threading.RLock()

    # --- low level ---------------------------------------------------
    def open(self) -> "Device":
        h = _k32.CreateFileW(
            self.path,
            GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            0,
            None,
        )
        if h in (None, wintypes.HANDLE(-1).value):
            raise OSError("CreateFile 失败 err=%d" % ctypes.get_last_error())
        self.handle = h
        if self.background:
            self._start_background()
        # 预热：后台心跳先跑一小会儿，固件才认后面的写帧（实测少了这步会“假成功”）
        if self._threads:
            time.sleep(WARMUP)
        return self

    def close(self) -> None:
        self._stop.set()
        for t in self._threads:
            t.join(timeout=1)
        self._threads.clear()
        if self.handle:
            _k32.CloseHandle(self.handle)
            self.handle = None

    def __enter__(self):
        return self.open() if self.handle is None else self

    def __exit__(self, *exc):
        self.close()
        return False

    def set_feature(self, buf: bytes) -> bool:
        b = ctypes.create_string_buffer(bytes(buf), REPORT_LEN)
        ok = _hid.HidD_SetFeature(self.handle, b, REPORT_LEN)
        return bool(ok)

    def get_feature(self, buf: bytes) -> bytes:
        n = len(buf)
        out = ctypes.create_string_buffer(n)
        got = wintypes.DWORD(0)
        _k32.DeviceIoControl(
            self.handle,
            IOCTL_HID_GET_FEATURE,
            ctypes.create_string_buffer(bytes(buf), n),
            n,
            out,
            n,
            ctypes.byref(got),
            None,
        )
        return out.raw[: got.value]

    # --- background traffic (official driver keeps these running) ----
    def _start_background(self) -> None:
        """心跳 + 轮询必须一直跑。

        实测：关掉这两条流量后，Feature 写会“假成功”（HidD_SetFeature 返回
        TRUE，灯却不动）；把它们打开，写帧才稳定生效。想排查干扰时可以
        SENTRY_T88_NO_BG=1 临时关掉。
        """
        if os.environ.get("SENTRY_T88_NO_BG") == "1":
            return

        def hb():
            i = 0
            while not self._stop.is_set():
                buf = HB_A if i % 2 == 0 else HB_B
                try:
                    with self._io_lock:
                        self.set_feature(buf)
                        self.get_feature(buf)
                except Exception:
                    return
                i += 1
                time.sleep(HB_INTERVAL)

        def poll():
            buf = frame(0x04, 0xF5)
            buf = bytes([0x00, 0x04, 0xF5, 0, 0, 0, 0, 0, 0])
            while not self._stop.is_set():
                try:
                    with self._io_lock:
                        self.get_feature(buf)
                except Exception:
                    return
                time.sleep(POLL_INTERVAL)

        for fn in (hb, poll):
            t = threading.Thread(target=fn, daemon=True)
            t.start()
            self._threads.append(t)



def sentry_active():
    _k32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    _k32.OpenMutexW.restype = wintypes.HANDLE
    handle = _k32.OpenMutexW(0x00100000, False, r"Local\AgentSunnyLightGui")
    if handle:
        _k32.CloseHandle(handle)
    return bool(handle)
