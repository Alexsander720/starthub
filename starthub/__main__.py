"""CLI entrypoint for `python -m starthub` and frozen `StartHub.exe`."""
from __future__ import annotations

import argparse
import ctypes
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys
import traceback
from typing import Optional

from starthub import __version__
from starthub.config import DEFAULT_CACHE_DIR, DEFAULT_CONFIG_PATH, IS_FROZEN, load_config
from starthub.doctor import format_diagnostics, run_diagnostics
from starthub.i18n import I18n
from starthub.providers import ProviderHub
from starthub.renderer import HubRenderer
from starthub.surface import IS_WINDOWS, InstanceWakeEvent, SingleInstanceGuard, ensure_interactive_desktop
from starthub.theme import Theme

_CLI_STDOUT_FLAGS = ("-h", "--help", "--version", "--doctor", "--render-test")


def _ensure_stdio_streams(argv: Optional[list[str]] = None) -> None:
    """Ensure stdout/stderr are writable in Windows GUI-subsystem frozen executables (`console=False`)."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    args = sys.argv[1:] if argv is None else list(argv)
    wants_console = any(flag in args for flag in _CLI_STDOUT_FLAGS)
    attached = False
    if wants_console and IS_WINDOWS:
        try:
            # ATTACH_PARENT_PROCESS = -1 (0xFFFFFFFF)
            attached = bool(ctypes.windll.kernel32.AttachConsole(ctypes.c_uint(-1)))
        except Exception:
            attached = False
    target = "CONOUT$" if attached else os.devnull
    if sys.stdout is None:
        try:
            sys.stdout = open(target, "w", encoding="utf-8", errors="replace")
        except OSError:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        try:
            sys.stderr = open(target, "w", encoding="utf-8", errors="replace")
        except OSError:
            sys.stderr = open(os.devnull, "w", encoding="utf-8")


def _show_fatal_error(exc: BaseException, log_file: Path) -> None:
    logging.getLogger("starthub").critical("Unhandled fatal error", exc_info=(type(exc), exc, exc.__traceback__))
    if IS_FROZEN and IS_WINDOWS:
        try:
            msg = (
                f"StartHub v{__version__} encountered an unexpected error:\n\n"
                f"{type(exc).__name__}: {exc}\n\n"
                f"Details saved to:\n{log_file}"
            )
            ctypes.windll.user32.MessageBoxW(None, msg, f"StartHub v{__version__} — Startup Error", 0x10)
        except Exception:
            pass


def configure_logging(cache_dir: Path) -> Path:
    log_dir = cache_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "starthub.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            RotatingFileHandler(str(log_file), maxBytes=2 * 1024 * 1024, backupCount=2, encoding="utf-8"),
        ],
    )
    return log_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="StartHub.exe" if IS_FROZEN else "python -m starthub",
        description="StartHub — Modular Windows 11 & Start11 acrylic companion panels.",
    )
    parser.add_argument("--version", action="version", version=f"StartHub {__version__}")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Path to config.json")
    parser.add_argument("--demo", action="store_true", help="Launch with rich synthetic demo data (no devices/keys needed)")
    parser.add_argument("--preview", action="store_true", help="Keep wings visible on screen without waiting for Start11")
    parser.add_argument("--settings", action="store_true", help="Open the GUI Settings window immediately on startup")
    parser.add_argument("--doctor", action="store_true", help="Print a sanitized environment diagnostics report and exit")
    parser.add_argument("--trigger", choices=("auto", "start11", "windows11", "hotkey"), default=None, help="Override trigger mode")
    parser.add_argument(
        "--preset",
        choices=("fluent_dark", "fluent_light", "amoled_black", "catppuccin_mocha", "nord", "tokyo_night"),
        default=None,
        help="Override theme visual preset",
    )
    parser.add_argument("--theme", choices=("multi_accent", "single_accent"), default=None, help="Override theme mode")
    parser.add_argument("--accent", default=None, help="Override accent color (#RRGGBB or 'windows')")
    parser.add_argument("--lang", choices=("en", "ru", "uk"), default=None, help="Override UI language")
    parser.add_argument("--render-test", type=Path, default=None, metavar="DIR", help="Render PNG snapshots headlessly into DIR and exit")
    parser.add_argument("--silent", action="store_true", help="Suppress startup tray notification and repeat-launch popup (useful for autostart at login)")
    parser.add_argument("--on-default", action="store_true", help=argparse.SUPPRESS)
    return parser


def _is_headless() -> bool:
    """Return True when running under pytest or in a non-interactive context."""
    return "PYTEST_CURRENT_TEST" in os.environ


def _show_already_running_dialog(title: str, message: str) -> None:
    """Display a MessageBoxW informing the user StartHub is already running. Isolated for unit testing/mocking."""
    try:
        ctypes.windll.user32.MessageBoxW(None, message, title, 0x40)  # MB_ICONINFORMATION
    except Exception:
        pass


def _load_already_running_strings(config_path: Path) -> tuple:
    """Return (title, message) for the already-running dialog with best-effort localization."""
    hotkey = "Alt+Space"
    lang = "en"
    try:
        cfg = load_config(config_path, demo=False)
        lang = str(cfg.get("language", "en"))
        hotkey = str(cfg.get("window", {}).get("hotkey", "Alt+Space"))
    except Exception:
        pass
    try:
        i18n = I18n(lang)
        return i18n.t("already_running.title"), i18n.t("already_running.message", hotkey=hotkey)
    except Exception:
        return (
            "StartHub",
            (
                f"StartHub is already running in the system tray (^ next to the clock).\n\n"
                f"To show panels: press {hotkey} or click Start.\n"
                "Settings: right-click the tray icon."
            ),
        )


def main(argv: list[str] | None = None) -> int:
    _ensure_stdio_streams(argv)
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.doctor:
        print(format_diagnostics(run_diagnostics(args.config)))
        return 0

    overrides = {}
    if args.lang:
        overrides["language"] = args.lang
    if args.theme or args.accent or args.preset:
        overrides["theme"] = {}
        if args.preset:
            overrides["theme"]["preset"] = args.preset
        if args.theme:
            overrides["theme"]["mode"] = args.theme
        if args.accent:
            overrides["theme"]["accent_color"] = args.accent
            overrides["theme"]["accent_explicit"] = True
    if args.trigger:
        overrides.setdefault("window", {})["trigger_mode"] = args.trigger

    # Detect first run before config is created (do not call load_config yet)
    is_first_run = not args.config.exists()

    if args.render_test is not None:
        out_dir: Path = args.render_test
        out_dir.mkdir(parents=True, exist_ok=True)
        cfg = load_config(args.config, demo=args.demo, overrides=overrides)
        i18n = I18n(cfg["language"])
        theme = Theme.from_config(cfg)
        renderer = HubRenderer(cfg, theme, i18n)
        hub = ProviderHub(cfg, i18n, demo=args.demo)
        snap = hub.snapshot()
        w_cfg = cfg["window"]
        if renderer.has_widgets("left", snap):
            im_l, _, _ = renderer.render_wing("left", w_cfg["left_width"], w_cfg["fallback_height"], snap, tile_pack_label="Minimal")
            im_l.save(out_dir / "left_wing.png")
        if renderer.has_widgets("right", snap):
            im_r, _, _ = renderer.render_wing("right", w_cfg["right_width"], w_cfg["fallback_height"], snap, tile_pack_label="Minimal")
            im_r.save(out_dir / "right_wing.png")
        renderer.render_center_strip_preview(snap).save(out_dir / "center_overlay.png")
        print(f"Rendered StartHub previews to {out_dir}")
        return 0

    ensure_interactive_desktop()

    guard: SingleInstanceGuard | None = None
    if not args.preview:
        guard = SingleInstanceGuard()
        if not guard.acquire():
            print("StartHub is already running (check your system tray).", file=sys.stderr)
            # Signal the running instance to bring its Settings window to the front
            InstanceWakeEvent.signal_running_instance()
            if IS_WINDOWS and not args.silent and not _is_headless():
                title, message = _load_already_running_strings(args.config)
                _show_already_running_dialog(title, message)
            return 0

    log_file = configure_logging(DEFAULT_CACHE_DIR)

    from starthub.app import StartHubApp

    try:
        app = StartHubApp(
            config_path=args.config,
            demo=args.demo,
            preview=args.preview,
            open_settings_on_start=args.settings or (is_first_run and not args.preview and not args.silent),
            is_first_run=is_first_run and not args.preview and not args.silent,
            overrides=overrides,
            silent=args.silent,
        )
        app.run()
    except Exception as exc:
        _show_fatal_error(exc, log_file)
        if not IS_FROZEN:
            traceback.print_exc()
        return 1
    finally:
        if guard is not None:
            guard.release()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
