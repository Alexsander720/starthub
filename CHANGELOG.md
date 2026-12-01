# Changelog

All notable changes to StartHub are documented in this file.

## [0.1.2] - 2026-12-01

### Fixed
- **Silent first-run UX (`u/hakuna_49` report):** On first launch (no `config.json`), the Settings window now opens automatically so new users immediately see the GUI and can choose trigger mode, enable widgets, or try Demo Mode — no more "nothing happened" mystery.
- **First-run tray balloon notification:** A friendly system tray notification is shown on first launch, explaining that StartHub is in the tray and how to open wings or access settings.
- **Second-instance double-click:** Double-clicking `StartHub.exe` while it is already running now brings the Settings window to the front via a named Windows event (`Local\StartHub_ShowSettings_Event`) and displays a localized info dialog explaining where the tray icon lives and how to open panels (skipped with `--silent`).
- **Silent autostart (`--silent`):** Added `--silent` CLI flag (used by `install.ps1 -AutoStart`) to suppress startup notifications, first-run auto-settings, and repeat-launch dialogs on Windows login; regular launches show a tray notification when running in the background.
- **Settings window focus restore:** `open_settings_window()` now calls `focus_force()` when the Settings window is already open but minimized or behind other windows.

## [0.1.1] - 2026-11-26

### Fixed
- **Portable `StartHub.exe` startup crash (`ImportError: attempted relative import with no known parent package`):** Added a dedicated top-level PyInstaller entrypoint (`starthub_launcher.py`), converted `starthub/__main__.py` to absolute imports, and collected all `starthub` + `winrt` submodules/DLLs in `starthub.spec`.
- **PyInstaller 6 frozen path separation (`BUNDLE_DIR` vs `APP_DIR`):** Bundled read-only assets (`locales/`, default `config.example.json`, default `packs/`) now load reliably from `sys._MEIPASS` (`_internal/`), while user-editable `config.json`, `cache/`, logs, `examples/`, and user `packs/` stay right next to `StartHub.exe`.
- **Frozen runtime safety:** Fixed `ensure_interactive_desktop()` respawn command for frozen executables (never passes `-m starthub` to `StartHub.exe`), switched Start11 Tile Pack Switcher to run in-process inside `StartHub.exe`, and added safe `stdout`/`stderr` handling for `console=False` Windows GUI builds when running `--version`, `--doctor`, or `--render-test`.
- **Automated frozen-EXE CI gate:** `release.yml` now copies `dist\StartHub` to an isolated temporary directory outside the repository and verifies `StartHub.exe --version`, `--doctor`, and `--demo --render-test` (all 3 rendered PNGs + bundled locales) before packaging and publishing any release.

## [0.1.0] - 2026-11-26

### Added
- **Multi-trigger Windows 11 support (`window.trigger_mode`):**
  - `auto` (tracks Stardock Start11 `DV2ControlHost` first, automatically falls back to native Windows 11 Start Menu `StartMenuExperienceHost` via `DWMWA_CLOAKED`)
  - `start11`, `windows11`, and standalone `hotkey` mode (`Alt+Space` global toggle via Win32 `RegisterHotKey`)
- **Ironclad Start11 Zero-Overlap & Click-Through Guard:**
  - Center Weather & Clock overlays use `WS_EX_TRANSPARENT` (100% click-through — tiles and context menus behind or near them are never blocked)
  - Double collision verification against both Start11 registry `tile_rects` and live native `LVM_GETITEMRECT` bounds with configurable `window.center_overlay_safety_margin` (default `14 px`)
  - Instant auto-hide on active Start11 search text, `#32768` context menus, or child popup occluders
  - Resilient Start11 `Groups` registry parsing across future Stardock updates; Weather automatically relocates into the side wing (`show_card: "auto"`) whenever tiles expand downward
- **Full Theme & Visual Customization Engine:**
  - **6 built-in presets** (`--preset` CLI flag & GUI selector): `fluent_dark`, `fluent_light` (frosted white + dark ink), `amoled_black`, `catppuccin_mocha`, `nord`, and `tokyo_night`
  - **Custom surface colors** (`theme.custom_colors`: `panel_bg`, `tile_bg`, `border`, `text_primary`, `text_secondary`) with automatic dark/light contrast adaptation
  - **Per-widget accent overrides** (`theme.role_overrides`) + `multi_accent` / `single_accent` / Windows DWM accent sync
  - **Shareable zero-secret profiles** (`Export Profile...` / `Import Profile...`) — exports only theme, layout, and window geometry with zero API keys, IPs, or personal paths
- **Smooth 120ms cubic ease-out fade-in** via `UpdateLayeredWindow` `SourceConstantAlpha`, single-instance mutex guard, 40ms low-power idle polling, and DPI/1080p adaptive wing widths (`adaptive_width`)
- **Rich Tier 1 zero-API-key widgets out of the box:**
  - **Audio Volume & 1-Click Output Switcher** (pure Windows Core Audio COM — master volume, mute, Headphones ⇄ Speakers ⇄ Monitor switching)
  - **System Monitor** with NVIDIA NVML/`nvidia-smi` + universal AMD/Intel Windows PDH GPU fallback
  - **Storage & Network** (auto-detected fixed drives + live Download/Upload throughput)
  - **Universal Peripherals & Bluetooth** (Windows BT/BLE PnP battery levels, Xbox/XInput, DualSense HID/DSX, Logitech Unifying/Bolt/Lightspeed, `auto_hide_offline` option)
  - **Local Quick Tasks** offline checklist with instant `+` creation dialog and seamless Todoist REST API v1 upgrade
  - **Focus / Pomodoro Timer** (25/5 Work & Break countdown with completion chime)
  - **Weather & Calendar** with free Open-Meteo city geocoding by name and smart `"show_card": "auto"` deduplication
  - **Customizable Quick Actions Bar** (Snip, Terminal, Lock, Settings, custom commands/URLs)
- **6-Tab GUI Settings & Visual Builders (`--settings` / Tray → Settings...):**
  - *Themes & Triggers* (6 presets, custom surface color pickers, per-widget color overrides, tile safety margin, triggers/hotkey)
  - *Widgets & Layout* (Balanced/Minimal/Productivity presets, enable/reorder `↑ ↓ ← →`, single-wing *Disable All*)
  - *Custom Cards & Actions* (GUI builders for Quick Actions buttons and Custom JSON cards)
  - *Weather & Peripherals*, *Integrations (Tier 2)* (including 1-click Philips Hue Bridge discovery, pairing & interactive room/light checkbox picker), and *Diagnostics & Updates*
  - Non-destructive config patching (`save_config_patch`) preserving `${ENV_VAR}` placeholders
- **Update Resilience & Config Migrations:**
  - Schema versioning (`config_version: 2`) with automatic non-destructive `migrate_config()`
  - Non-intrusive 24h cached GitHub Releases update checker (`starthub/updater.py`) — never auto-downloads or executes code
  - 1-click `Update.cmd` / `update.ps1` safe updater with automatic `config.json` backup to `cache/backups/`
- **Tier 2 opt-in modules:** EcoFlow DELTA 3/2 Cloud MQTT (TLS 8883 + Protobuf/JSON, bounded 2 MB rotating logs, atomic writes), Universal Smart Lights (**Philips Hue** LAN HTTPS + **Home Assistant** for Xiaomi/Yeelight/Tuya/Aqara/IKEA/Tapo/Govee/Zigbee + **WLED** LED strips, 1–4 tile grid + Right-Click dimmer selection), Android Phone Hub (ADB + scrcpy + clipboard screenshots + gallery + opt-in SMS/2FA), Custom JSON cards (`columns`, `hero`, `list` layouts + 6 ready scripts in `examples/custom_json/` including AI Quotas & Monthly Tracker), and Start11 Tile Pack Switcher with `--export` snapshot
- **Diagnostics, Docs & Distribution:** `python -m starthub --doctor`, `docs/CUSTOMIZATION.md` complete customization manual, `Install.cmd` / `StartHub.cmd` / `Update.cmd` launchers, fixed `install.ps1` (skips Windows 11 Microsoft Store Python alias, supports `-InstallPython`), PyInstaller `starthub.spec`, and automated GitHub Actions portable EXE release workflow
- **Multi-language UI & Docs:** English, Ukrainian (`README.uk.md`), and Russian (`README.ru.md`)
