# Brightness Controller

A lightweight Windows tool for controlling the brightness of **external monitors connected via HDMI or DisplayPort** — for setups where the Windows brightness slider is greyed out.

Supports hardware control (DDC/CI) and software dimming (Magnification API). Works with Samsung OLED G9 and most other external monitors.

---

## Table of Contents

- [Quick Start](#quick-start)
- [Building from Source](#building-from-source)
- [First Launch Walkthrough](#first-launch-walkthrough)
- [How to Use](#how-to-use)
- [Monitor Setup Tips](#monitor-setup-tips)
- [Troubleshooting](#troubleshooting)
- [How It Works](#how-it-works)
- [FAQ](#faq)
- [License](#license)

---

## Quick Start

> **Just want to use it? No Python needed — grab the pre-built exe.**

1. Go to the [Releases](../../releases) page
2. Download `brightness.exe` from the latest release
3. Double-click it — no installation required

That's it. The app runs immediately and puts an icon in your system tray.

---

## Building from Source

If you'd rather build it yourself (or you don't trust a random exe from the internet — fair enough).

### Prerequisites

- Windows 10 or 11
- Python 3.8 or later — download from [python.org](https://www.python.org/downloads/)
  - During installation, check **"Add Python to PATH"**

### Steps

**1. Clone or download this repository**

```
git clone https://github.com/YOUR_USERNAME/brightness.git
cd brightness
```

Or click the green **Code** button → **Download ZIP**, then extract it.

**2. Run the build script**

Double-click `build.bat`.

It will automatically:
- Install the required Python packages (`pystray`, `Pillow`, `PyInstaller`)
- Compile everything into a single `brightness.exe`
- Clean up the temporary build files

The finished exe will be at `dist\brightness.exe`. You can copy it anywhere.

**3. (Optional) Run without building**

If you have Python installed you can skip the build entirely and just run the script directly:

```
pip install pystray pillow
python brightness.py
```

---

## First Launch Walkthrough

When you first run `brightness.exe`:

**Step 1 — The panel appears**

A small dark panel opens in the bottom-right corner of your screen. It shows:
- The current brightness percentage
- Which control method is active (see below)
- A slider and two buttons

**Step 2 — Check the control mode**

Look at the line below the title:

| What it says | What it means |
|---|---|
| `Mode: Hardware (DDC/CI)` | The app is talking directly to your monitor. This is the best mode — works even with HDR enabled. |
| `Mode: Software (Magnification API)` | Your monitor didn't respond to DDC/CI, so the app is using Windows software dimming instead. Works in SDR mode. |

**Step 3 — Adjust brightness**

Drag the slider left to dim, right to brighten. Your setting is saved automatically.

**Step 4 — Close to tray**

Click **Close** (or press `Escape`) to hide the panel. The app keeps running in the background with a ☀ icon in the system tray.

To reopen the panel: **left-click** the tray icon.
To quit: **right-click** the tray icon → **Quit**.

---

## How to Use

### Slider
Drag left to dim, right to brighten. Range is 10%–100% (stops at 10% to avoid completely blacking out your screen).

### Keyboard shortcuts
With the panel focused:

| Key | Action |
|---|---|
| `←` or `↓` | Dim by 5% |
| `→` or `↑` | Brighten by 5% |
| `Escape` | Hide the panel |

### Reset to 100%
Click the **Reset 100%** button to instantly restore full brightness.

### Autostart with Windows
The app doesn't add itself to startup automatically. To make it start with Windows:

1. Press `Win + R`, type `shell:startup`, press Enter
2. Create a shortcut to `brightness.exe` in that folder

---

## Monitor Setup Tips

### Samsung OLED G9 (and other Samsung monitors)

DDC/CI may be disabled by default on Samsung monitors. To enable it:

1. Press the monitor's joystick button to open the OSD menu
2. Go to **Menu → System** (or **Setup**)
3. Find **DisplayPort Ver.** or **HDMI Mode** — set to the highest version your cable supports
4. Look for **DDC/CI** — make sure it is set to **On**

If you're using the monitor in **Game Mode**, DDC/CI may be bypassed. Switch to a standard picture mode if hardware control isn't working.

### Other monitors

Most monitors have DDC/CI buried in the OSD under names like:
- **DDC/CI** (most common)
- **Smart Energy Saving**
- **PC Control**

Check under **General**, **Setup**, or **Advanced** in your monitor's menu.

### HDMI cable requirements

DDC/CI communicates over the same cable as the video signal. Most HDMI 1.4+ and DisplayPort cables support it. If hardware mode isn't working but you've enabled DDC/CI in the OSD, try a different cable.

---

## Troubleshooting

### The slider moves but nothing happens

**If mode shows `Software (Magnification API)`:**
- The app is dimming the screen via Windows — check that your display isn't in HDR mode, as software dimming doesn't affect HDR output
- If HDR is on, switch to Hardware mode by enabling DDC/CI in your monitor's OSD (see [Monitor Setup Tips](#monitor-setup-tips))

**If mode shows `Hardware (DDC/CI)` but nothing changes:**
- Restart the app after enabling DDC/CI in the monitor OSD — the monitor needs to be re-enumerated
- Try unplugging and replugging the cable

### Works in SDR but not in HDR mode

Software dimming (Magnification API) only works in SDR. When Windows HDR is enabled, only DDC/CI hardware control will have any effect. Make sure DDC/CI is enabled in the monitor's OSD.

### App doesn't appear in the system tray

If `pystray` couldn't initialize (this can happen occasionally on first run), the panel will open as a standalone window instead of a tray app. This is normal fallback behavior.

### Antivirus flags the exe

PyInstaller bundles a Python interpreter inside the exe and unpacks it at runtime — this pattern sometimes triggers heuristic antivirus warnings. The source code is fully auditable here. If you don't trust the pre-built exe, follow the [Building from Source](#building-from-source) instructions to compile it yourself.

### Multiple monitors behave differently

In DDC/CI mode the app sends the brightness command to **all connected monitors**. If one monitor supports DDC/CI and another doesn't, only the compatible one will respond — the other will be unaffected (not broken). Software mode applies to the full virtual desktop across all screens.

### The app won't start / nothing happens

1. Make sure you're on Windows 10 or 11
2. Try right-clicking `brightness.exe` → **Run as administrator** (only needed if your system has unusual permission restrictions)
3. Check that `magnification.dll` and `dxva2.dll` exist in `C:\Windows\System32\` — they should be present on any modern Windows install

---

## How It Works

### DDC/CI (hardware mode)

DDC/CI is an industry standard (part of the VESA Monitor Control Command Set) that lets software send commands to a monitor over the same cable carrying the video signal. Windows exposes this through `dxva2.dll` — no driver installation needed.

The app calls:
```
GetPhysicalMonitorsFromHMONITOR  →  enumerate connected monitors
GetMonitorBrightness             →  read current level and min/max range
SetMonitorBrightness             →  set brightness
```

On startup, it reads the monitor's own min/max brightness range and scales the slider accordingly, so 100% always means the monitor's maximum and 10% is near its minimum.

### Magnification API (software mode)

When DDC/CI isn't available, the app applies a 5×5 colour transformation matrix to the entire desktop using `magnification.dll`:

```
MagSetFullscreenColorEffect( [[b,0,0,0,0],
                               [0,b,0,0,0],
                               [0,0,b,0,0],
                               [0,0,0,1,0],
                               [0,0,0,0,1]] )
```

Setting `b` below `1.0` scales RGB output proportionally. Because this is applied at the compositor level (before the frame reaches the monitor), it avoids the limitations of overlay-based tools like PangoBright, which can fail on OLED and HDR displays.

---

## FAQ

**Does this work without admin rights?**
Yes. Neither DDC/CI nor the Magnification API requires elevated permissions on Windows 10/11.

**Will it affect all monitors or just the primary?**
DDC/CI mode sends to all physical monitors. Software mode applies to the full desktop (all screens).

**Does it work over USB-C / Thunderbolt?**
Yes, as long as the connection carries a display signal with DDC support (most do).

**Does it work in full-screen games?**
Software mode (Magnification API) may not affect exclusive full-screen applications. DDC/CI hardware mode will still work since it controls the monitor directly.

**Where is my brightness setting saved?**
In your user profile: `C:\Users\YOUR_NAME\.brightness_ctrl.json`. You can delete this file to reset to defaults.

**Can I run multiple instances?**
No — the app uses a system mutex to prevent this. If you launch it while it's already running, the second instance exits immediately.

---

## License

[CC0 1.0 Universal](LICENSE) — public domain dedication. No copyright claimed. Use it for anything, no attribution required.
