"""Windows'ta DPI'dan bağımsız tam ekran (pencere stili + WINDOWPLACEMENT kaydı).

pywebview'in toggle_fullscreen'i %200 ölçekli ekranda çıkışta pencereyi iki kat boyutla ekran dışına koyuyordu
(ölçülen: 2560x1600 ekranda çıkış sonrası -165,581 / 2590x1630). Burada pencerenin kendi yerleşimi saklanıp
aynen geri yüklenir; tam ekranda pencere çerçevesiz olarak bulunduğu monitörü kaplar.
"""
import ctypes
import os
from ctypes import wintypes as w

u = ctypes.windll.user32
u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
u.GetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int]
u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
u.SetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int, ctypes.c_ssize_t]

GWL_STYLE = -16
WS_CERCEVE = 0x00C00000 | 0x00040000 | 0x00080000 | 0x00020000 | 0x00010000   # CAPTION|THICKFRAME|SYSMENU|MIN|MAX
SWP_FRAMECHANGED, SWP_NOOWNERZORDER, SWP_NOMOVE, SWP_NOSIZE, SWP_NOZORDER = 0x0020, 0x0200, 0x0002, 0x0001, 0x0004
MONITOR_DEFAULTTONEAREST = 2


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT), ("rcWork", w.RECT), ("dwFlags", w.DWORD)]


class WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [("length", w.UINT), ("flags", w.UINT), ("showCmd", w.UINT), ("ptMinPosition", w.POINT),
                ("ptMaxPosition", w.POINT), ("rcNormalPosition", w.RECT), ("rcDevice", w.RECT)]


def pencere_bul(baslik: str) -> int | None:
    """Bu sürecin verilen başlıklı görünür üst düzey penceresi."""
    bulunan = []
    pid_bu = os.getpid()

    def cb(h, _):
        pid = w.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value == pid_bu and u.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(h, b, 256)
            if b.value == baslik:
                bulunan.append(h)
        return True

    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, w.HWND, w.LPARAM)(cb), 0)
    return bulunan[0] if bulunan else None


class TamEkran:
    def __init__(self):
        self.acik = False
        self._stil = None
        self._yer = None

    def ayarla(self, hwnd: int, ac: bool):
        if not hwnd or ac == self.acik:
            return
        if ac:
            self._stil = u.GetWindowLongPtrW(hwnd, GWL_STYLE)
            self._yer = WINDOWPLACEMENT(length=ctypes.sizeof(WINDOWPLACEMENT))
            u.GetWindowPlacement(hwnd, ctypes.byref(self._yer))
            mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
            u.GetMonitorInfoW(u.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST), ctypes.byref(mi))
            r = mi.rcMonitor
            u.SetWindowLongPtrW(hwnd, GWL_STYLE, self._stil & ~WS_CERCEVE)
            u.SetWindowPos(hwnd, 0, r.left, r.top, r.right - r.left, r.bottom - r.top, SWP_NOOWNERZORDER | SWP_FRAMECHANGED)
        else:
            u.SetWindowLongPtrW(hwnd, GWL_STYLE, self._stil)
            u.SetWindowPlacement(hwnd, ctypes.byref(self._yer))
            u.SetWindowPos(hwnd, 0, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOOWNERZORDER | SWP_FRAMECHANGED)
        self.acik = ac
