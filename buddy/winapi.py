"""Optional Windows extras. Everything is a harmless no-op elsewhere."""
import sys
import threading

WINDOWS = sys.platform == "win32"


def round_corners(tk_id):
    """Rounded window corners on Windows 11."""
    if not WINDOWS:
        return
    import ctypes
    from ctypes import wintypes as w
    user32 = ctypes.WinDLL("user32")
    user32.GetAncestor.restype, user32.GetAncestor.argtypes = w.HWND, [w.HWND, w.UINT]
    dwm = ctypes.WinDLL("dwmapi")
    dwm.DwmSetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]
    value = ctypes.c_int(2)  # DWMWCP_ROUND
    dwm.DwmSetWindowAttribute(user32.GetAncestor(tk_id, 2), 33, ctypes.byref(value), 4)


def dark_title_bar(tk_id):
    if not WINDOWS:
        return
    import ctypes
    from ctypes import wintypes as w
    user32 = ctypes.WinDLL("user32")
    user32.GetAncestor.restype, user32.GetAncestor.argtypes = w.HWND, [w.HWND, w.UINT]
    dwm = ctypes.WinDLL("dwmapi")
    dwm.DwmSetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]
    value = ctypes.c_int(1)
    dwm.DwmSetWindowAttribute(user32.GetAncestor(tk_id, 2), 20, ctypes.byref(value), 4)


def desktop_bounds(root):
    """(left, top, right, bottom) around all monitors."""
    if WINDOWS:
        import ctypes
        metric = ctypes.windll.user32.GetSystemMetrics
        left, top = metric(76), metric(77)
        return left, top, left + metric(78), top + metric(79)
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def global_hotkey(callback):
    """Call callback (from a background thread) on Ctrl+Alt+Space."""
    if not WINDOWS:
        return

    def listen():
        import ctypes
        from ctypes import wintypes as w
        user32 = ctypes.WinDLL("user32")
        if not user32.RegisterHotKey(None, 1, 0x0001 | 0x0002 | 0x4000, 0x20):
            print("Ctrl+Alt+Space is already used by another program.")
            return
        message = w.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == 0x0312:  # WM_HOTKEY
                callback()

    threading.Thread(target=listen, daemon=True).start()
