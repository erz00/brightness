#!/usr/bin/env python3
"""
Brightness Controller for Windows
Tries DDC/CI hardware control first (best for OLED/HDR monitors like Samsung G9),
falls back to Magnification API software dimming.
"""
import sys
import os
import json
import math
import atexit
import threading
import ctypes
from ctypes import wintypes, Structure, POINTER, byref, c_float, c_wchar, WINFUNCTYPE

if sys.platform != "win32":
    sys.exit("Windows only.")

# ---------------------------------------------------------------------------
# Single-instance guard
# ---------------------------------------------------------------------------
_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "BrightnessCtrl_Mutex_v1")
if ctypes.windll.kernel32.GetLastError() == 183:   # ERROR_ALREADY_EXISTS
    sys.exit(0)

# ---------------------------------------------------------------------------
# DDC/CI  (hardware brightness via dxva2.dll)
# ---------------------------------------------------------------------------
_u32  = ctypes.windll.user32
_dxva = ctypes.windll.dxva2


class _PhysMon(Structure):
    _fields_ = [
        ("hPhysicalMonitor",          wintypes.HANDLE),
        ("szPhysicalMonitorDescription", c_wchar * 128),
    ]


_EnumProc = WINFUNCTYPE(
    wintypes.BOOL,
    wintypes.HMONITOR,
    wintypes.HDC,
    POINTER(wintypes.RECT),
    wintypes.LPARAM,
)


def _enum_physical_monitors():
    hmons = []

    @_EnumProc
    def _cb(hm, hdc, r, p):
        hmons.append(hm)
        return 1

    _u32.EnumDisplayMonitors(None, None, _cb, 0)

    out = []
    for hm in hmons:
        n = wintypes.DWORD()
        if _dxva.GetNumberOfPhysicalMonitorsFromHMONITOR(hm, byref(n)) and n.value:
            arr = (_PhysMon * n.value)()
            if _dxva.GetPhysicalMonitorsFromHMONITOR(hm, n.value, arr):
                out += [arr[i].hPhysicalMonitor for i in range(n.value)]
    return out


def _ddc_read(handles):
    """Return (current, min, max) from the first responding monitor, or None."""
    mn, cur, mx = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
    for h in handles:
        try:
            if _dxva.GetMonitorBrightness(h, byref(mn), byref(cur), byref(mx)):
                return cur.value, mn.value, mx.value
        except Exception:
            pass
    return None


def _ddc_set(handles, level):
    for h in handles:
        try:
            _dxva.SetMonitorBrightness(h, int(level))
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Magnification API  (software color-matrix dimming)
# ---------------------------------------------------------------------------
class _MagEffect(Structure):
    _fields_ = [("transform", c_float * 25)]


try:
    _mag = ctypes.windll.magnification
    _mag_ok = bool(_mag.MagInitialize())
except Exception:
    _mag = None
    _mag_ok = False


def _mag_set(level_pct):
    """level_pct: 0–100  (100 = no change)"""
    if not _mag_ok:
        return False
    b = max(0.0, min(1.0, level_pct / 100.0))
    e = _MagEffect()
    for i, v in enumerate([
        b, 0, 0, 0, 0,
        0, b, 0, 0, 0,
        0, 0, b, 0, 0,
        0, 0, 0, 1, 0,
        0, 0, 0, 0, 1,
    ]):
        e.transform[i] = v
    return bool(_mag.MagSetFullscreenColorEffect(byref(e)))


def _mag_reset():
    _mag_set(100)


atexit.register(_mag_reset)

# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------
_CFG = os.path.join(os.path.expanduser("~"), ".brightness_ctrl.json")


def _load_cfg():
    try:
        d = json.load(open(_CFG, encoding="utf-8"))
        return int(d.get("v", 100))
    except Exception:
        return 100


def _save_cfg(v):
    try:
        json.dump({"v": v}, open(_CFG, "w", encoding="utf-8"))
    except Exception:
        pass


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
import tkinter as tk
from tkinter import ttk

_BG      = "#1a1a2e"
_FG      = "#e8e8ff"
_FG_DIM  = "#6c7086"
_FG_VAL  = "#cdd6f4"
_BTN_BG  = "#313244"
_BTN_HOV = "#45475a"
_ACCENT  = "#89b4fa"


class BrightnessApp:
    def __init__(self):
        self.monitors   = _enum_physical_monitors()
        ddc_info        = _ddc_read(self.monitors)
        self.use_ddc    = ddc_info is not None
        self.ddc_min    = ddc_info[1] if ddc_info else 0
        self.ddc_max    = ddc_info[2] if ddc_info else 100

        # Starting level: prefer reading from monitor if DDC available
        if self.use_ddc and ddc_info:
            self.level = ddc_info[0]
        else:
            self.level = _load_cfg()

        self.root       = None
        self.panel      = None
        self.tray       = None
        self._timer     = None   # debounce timer id

    # -------------------------------------------------------------------
    def _apply(self, v):
        self.level = int(v)
        # Debounce: DDC commands are slow (~200 ms each)
        if self._timer is not None:
            self.root.after_cancel(self._timer)
        self._timer = self.root.after(60, self._do_apply)

    def _do_apply(self):
        self._timer = None
        if self.use_ddc:
            # Scale slider (10–100) to monitor range
            scaled = round(self.ddc_min + (self.level / 100.0) * (self.ddc_max - self.ddc_min))
            _ddc_set(self.monitors, scaled)
        else:
            _mag_set(self.level)
        _save_cfg(self.level)
        if self.tray:
            self.tray.title = f"Brightness: {self.level}%"

    # -------------------------------------------------------------------
    def _open_panel(self):
        if self.panel and self.panel.winfo_exists():
            self.panel.deiconify()
            self.panel.lift()
            self.panel.focus_force()
            return

        p = tk.Toplevel(self.root)
        self.panel = p
        p.title("Brightness")
        p.resizable(False, False)
        p.attributes("-topmost", True)
        p.configure(bg=_BG)
        p.protocol("WM_DELETE_WINDOW", p.withdraw)

        sw = p.winfo_screenwidth()
        sh = p.winfo_screenheight()
        W, H = 350, 175
        p.geometry(f"{W}x{H}+{sw - W - 20}+{sh - H - 70}")

        # ── Title ──────────────────────────────────────────────────────
        tk.Label(p, text="☀  Brightness Control",
                 bg=_BG, fg=_FG, font=("Segoe UI", 13, "bold")
                 ).pack(pady=(14, 2))

        mode = "Hardware (DDC/CI)" if self.use_ddc else "Software (Magnification API)"
        if not self.use_ddc and not _mag_ok:
            mode = "⚠ No control method available"
        tk.Label(p, text=f"Mode: {mode}",
                 bg=_BG, fg=_FG_DIM, font=("Segoe UI", 8)
                 ).pack()

        # ── Percentage ─────────────────────────────────────────────────
        pct_var = tk.StringVar(value=f"{self.level}%")
        tk.Label(p, textvariable=pct_var,
                 bg=_BG, fg=_ACCENT, font=("Segoe UI", 12, "bold")
                 ).pack()

        # ── Slider ─────────────────────────────────────────────────────
        slider_var = tk.IntVar(value=self.level)

        def on_slide(val):
            v = int(float(val))
            pct_var.set(f"{v}%")
            self._apply(v)

        def on_key(delta):
            new_v = max(10, min(100, slider_var.get() + delta))
            slider_var.set(new_v)
            on_slide(new_v)

        ttk.Style().configure("Bright.Horizontal.TScale")
        slider = ttk.Scale(p, from_=10, to=100, orient="horizontal",
                           variable=slider_var, command=on_slide, length=300)
        slider.pack(pady=4, padx=25)

        p.bind("<Left>",  lambda e: on_key(-5))
        p.bind("<Right>", lambda e: on_key(5))
        p.bind("<Down>",  lambda e: on_key(-5))
        p.bind("<Up>",    lambda e: on_key(5))
        p.bind("<Escape>", lambda e: p.withdraw())

        # ── Buttons ────────────────────────────────────────────────────
        btn_row = tk.Frame(p, bg=_BG)
        btn_row.pack(pady=(6, 12))

        def _btn(parent, text, cmd):
            b = tk.Button(parent, text=text, command=cmd,
                          bg=_BTN_BG, fg=_FG_VAL, relief="flat",
                          padx=14, pady=5, font=("Segoe UI", 9),
                          activebackground=_BTN_HOV, activeforeground=_FG,
                          cursor="hand2", bd=0)
            b.pack(side="left", padx=5)
            return b

        def reset_100():
            slider_var.set(100)
            on_slide(100)

        _btn(btn_row, "Close",      p.withdraw)
        _btn(btn_row, "Reset 100%", reset_100)

        p.focus_force()

    # -------------------------------------------------------------------
    def _quit(self):
        _mag_reset()
        _save_cfg(self.level)
        if self.tray:
            self.tray.stop()
        if self.root:
            self.root.quit()

    # -------------------------------------------------------------------
    def run(self):
        self.root = tk.Tk()
        self.root.withdraw()

        # Apply saved brightness immediately
        if self.use_ddc:
            scaled = round(self.ddc_min + (self.level / 100.0) * (self.ddc_max - self.ddc_min))
            _ddc_set(self.monitors, scaled)
        elif _mag_ok:
            _mag_set(self.level)

        # ── System tray ────────────────────────────────────────────────
        try:
            import pystray
            from PIL import Image, ImageDraw

            img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            cx = cy = 32
            d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=(255, 215, 50, 255))
            for deg in range(0, 360, 45):
                r = math.radians(deg)
                d.line(
                    [cx + 14 * math.cos(r), cy + 14 * math.sin(r),
                     cx + 22 * math.cos(r), cy + 22 * math.sin(r)],
                    fill=(255, 215, 50, 255), width=3,
                )

            menu = pystray.Menu(
                pystray.MenuItem("Adjust Brightness", self._open_panel, default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit", self._quit),
            )
            self.tray = pystray.Icon(
                "brightness", img, f"Brightness: {self.level}%", menu
            )
            threading.Thread(target=self.tray.run, daemon=True).start()

        except ImportError:
            # pystray not installed — show a persistent window instead
            self.tray = None

        self.root.after(250, self._open_panel)
        self.root.mainloop()


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    BrightnessApp().run()
