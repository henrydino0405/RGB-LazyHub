# RGB Hub

**English** | [繁體中文](README.zh-TW.md)

One clean window for all the RGB lighting in your Windows PC: motherboard, graphics card, memory, mouse and more.
RGB Hub is a friendly interface on top of [OpenRGB](https://codeberg.org/OpenRGB/OpenRGB), which is included.

![RGB Hub in dark mode](docs/dark.png)

<details>
<summary>Light mode</summary>

![RGB Hub in light mode](docs/light.png)
</details>

## Features

- 32 effects in four groups, with a live preview
- The same effect everywhere, or a different one for each device
- Main and second color can each stay fixed, cycle, or change at random
- Quick scenes, random effects, auto shuffle and saved profiles
- Light and dark appearance, or the same as Windows
- English and Traditional Chinese
- Runs in the tray, and can start with Windows without a UAC prompt

## Install

1. Download `RGB_Hub_Setup_x.y.z.exe` from the [Releases page](https://github.com/henrydino0405/RGB-LazyHub/releases/latest) and run it.
2. The installer is not code-signed, so Windows SmartScreen may warn you. Choose **More info → Run anyway** if you trust it.
3. For **memory (RAM) lighting**, also install the [PawnIO](https://github.com/namazso/PawnIO.Setup/releases) driver. Other devices work without it.

Requires 64-bit Windows 10 or 11. Windows asks for administrator rights during installation and when OpenRGB starts, because memory lighting needs them.

## Good to know

- **Use one lighting program per device.** Turn off lighting control in Armoury Crate, iCUE, Synapse and the like for devices that RGB Hub controls, or they will override each other.
- **ARGB headers stay dark?** A motherboard cannot tell how many LEDs are connected. Click **LEDs** next to it and enter the number.
- **NZXT devices** are left to NZXT CAM by default. You can change this in Settings.
- **A device is missing?** RGB Hub controls what OpenRGB supports, plus the ASUS ROG Azoth X keyboard (by cable or its own receiver, not the ROG Omni receiver). That keyboard shows one color at a time, not per-key effects. Check the [OpenRGB device list](https://openrgb.org/devices.html).
- **Start with Windows** creates a scheduled task that runs RGB Hub with administrator rights, which avoids a UAC prompt at every logon. For that reason RGB Hub is always installed in `Program Files`, and OpenRGB uses its own settings folder there: plugins in your user folder are not loaded.

Tested on one PC so far: ASUS ROG STRIX B850-F, ASUS ROG Astral RTX 5090, Corsair Vengeance RGB DDR5, Razer Basilisk V3 Pro and Mouse Dock Pro, ASUS ROG Azoth X. Reports about other hardware are welcome.

RGB Hub talks only to OpenRGB on your own computer. It collects nothing and sends nothing to the internet. Settings are stored in `%APPDATA%\RGB Hub`.

## Build it yourself

You need Python 3.13, [Inno Setup 6](https://jrsoftware.org/isinfo.php), and the [OpenRGB 1.1](https://codeberg.org/OpenRGB/OpenRGB/releases/tag/release_1.1) Windows 64-bit zip unpacked into `openrgb\`, so that `openrgb\OpenRGB Windows 64-bit\OpenRGB.exe` exists.

```powershell
py -m pip install -r requirements-build.txt
py rgb_hub.pyw      # run from source
.\build.ps1         # test and build the installer into dist\
```

GitHub Actions does the same for every change ([build.yml](.github/workflows/build.yml)). To release a version, change `APP_VERSION` in `rgb_hub.pyw` and push a matching tag such as `v1.2.0`: a draft release with the installer is prepared, ready to be published by hand.

| File | Contents |
| --- | --- |
| `rgb_hub.pyw` | The window |
| `effects.py` | The 32 effects |
| `engine.py` | OpenRGB connection, settings, start with Windows |
| `asus_keyboard.py` | ROG Azoth X keyboard, which OpenRGB 1.1 does not support |
| `i18n.py` | All text in both languages |
| `tray.py` | Tray icon |

## License

[GNU GPL v3](LICENSE). Included software is listed in [THIRD_PARTY.md](THIRD_PARTY.md).
