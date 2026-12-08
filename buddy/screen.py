"""Screenshot of one monitor using only the Windows API (ctypes) and zlib."""
import struct
import sys
import zlib

SUPPORTED = sys.platform == "win32"


def png(width, height, bgra):
    """Encode top-down BGRA pixels as an RGB PNG."""
    rgb = bytearray(width * height * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = bgra[2::4], bgra[1::4], bgra[0::4]
    stride = width * 3
    raw = b"".join(b"\0" + rgb[y * stride:(y + 1) * stride] for y in range(height))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 3)) + chunk(b"IEND", b"")


def hide_from_capture(hwnd):
    """Windows 10 2004+: keep our own window out of screenshots."""
    if SUPPORTED:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        user32.GetAncestor.restype = wintypes.HWND
        user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.SetWindowDisplayAffinity(user32.GetAncestor(hwnd, 2), 0x11)


def grab(x, y, max_width=1600):
    """Capture the monitor containing point (x, y). Returns (width, height, bgra bytes)."""
    import ctypes
    from ctypes import wintypes as w

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT), ("rcWork", w.RECT), ("dwFlags", w.DWORD)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", w.DWORD), ("biWidth", w.LONG), ("biHeight", w.LONG), ("biPlanes", w.WORD),
                    ("biBitCount", w.WORD), ("biCompression", w.DWORD), ("biSizeImage", w.DWORD),
                    ("biXPelsPerMeter", w.LONG), ("biYPelsPerMeter", w.LONG), ("biClrUsed", w.DWORD),
                    ("biClrImportant", w.DWORD)]

    user32 = ctypes.WinDLL("user32")
    gdi32 = ctypes.WinDLL("gdi32")

    def sig(fn, restype, *argtypes):
        fn.restype, fn.argtypes = restype, list(argtypes)

    sig(user32.MonitorFromPoint, w.HANDLE, w.POINT, w.DWORD)
    sig(user32.GetMonitorInfoW, w.BOOL, w.HANDLE, ctypes.POINTER(MONITORINFO))
    sig(user32.GetDC, w.HDC, w.HWND)
    sig(user32.ReleaseDC, ctypes.c_int, w.HWND, w.HDC)
    sig(gdi32.CreateCompatibleDC, w.HDC, w.HDC)
    sig(gdi32.CreateCompatibleBitmap, w.HBITMAP, w.HDC, ctypes.c_int, ctypes.c_int)
    sig(gdi32.SelectObject, w.HGDIOBJ, w.HDC, w.HGDIOBJ)
    sig(gdi32.SetStretchBltMode, ctypes.c_int, w.HDC, ctypes.c_int)
    sig(gdi32.StretchBlt, w.BOOL, w.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        w.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.DWORD)
    sig(gdi32.GetDIBits, ctypes.c_int, w.HDC, w.HBITMAP, w.UINT, w.UINT, ctypes.c_void_p,
        ctypes.c_void_p, w.UINT)
    sig(gdi32.DeleteObject, w.BOOL, w.HGDIOBJ)
    sig(gdi32.DeleteDC, w.BOOL, w.HDC)

    info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    if not user32.GetMonitorInfoW(user32.MonitorFromPoint(w.POINT(x, y), 2), ctypes.byref(info)):
        raise OSError("Could not find the monitor")
    rect = info.rcMonitor
    sw, sh = rect.right - rect.left, rect.bottom - rect.top
    width = min(sw, max_width)
    height = sh * width // sw
    screen_dc = user32.GetDC(None)
    memory_dc = gdi32.CreateCompatibleDC(screen_dc)
    bitmap = gdi32.CreateCompatibleBitmap(screen_dc, width, height)
    try:
        old = gdi32.SelectObject(memory_dc, bitmap)
        gdi32.SetStretchBltMode(memory_dc, 4)  # HALFTONE
        ok = gdi32.StretchBlt(memory_dc, 0, 0, width, height, screen_dc, rect.left, rect.top, sw, sh, 0x00CC0020)
        gdi32.SelectObject(memory_dc, old)
        header = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=width,
                                  biHeight=-height, biPlanes=1, biBitCount=32)
        buffer = ctypes.create_string_buffer(width * height * 4)
        if not ok or not gdi32.GetDIBits(memory_dc, bitmap, 0, height, buffer, ctypes.byref(header), 0):
            raise OSError("Screen capture failed")
        return width, height, buffer.raw
    finally:
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory_dc)
        user32.ReleaseDC(None, screen_dc)


def changed(previous, bgra, step=4099 * 4):
    """Return (sample, whether enough changed since the previous sample)."""
    sample = bgra[1::step]
    if previous is None or len(previous) != len(sample):
        return sample, True
    different = sum(abs(a - b) > 12 for a, b in zip(sample, previous))
    return sample, different > max(2, len(sample) // 150)
