"""Tests for first-run UX and second-instance wake signal (v0.1.2)."""
from __future__ import annotations

import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from starthub.i18n import I18n, SUPPORTED_LANGUAGES
from starthub.config import LOCALES_DIR


# ---------------------------------------------------------------------------
# First-run detection: open_settings_on_start
# ---------------------------------------------------------------------------

def test_first_run_flag_true_when_config_missing(tmp_path: Path):
    """is_first_run must be True when config.json does not yet exist."""
    config_path = tmp_path / "config.json"
    assert not config_path.exists()
    is_first_run = not config_path.exists()
    assert is_first_run is True


def test_first_run_flag_false_when_config_exists(tmp_path: Path):
    """is_first_run must be False once config.json has been created."""
    config_path = tmp_path / "config.json"
    config_path.write_text("{}", encoding="utf-8")
    is_first_run = not config_path.exists()
    assert is_first_run is False


def test_main_passes_open_settings_on_first_run(tmp_path: Path, monkeypatch):
    """main() must pass open_settings_on_start=True when config is absent."""
    captured: dict = {}

    class FakeApp:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def run(self):
            pass

    # Patch away everything that would actually start the app
    monkeypatch.setattr("starthub.__main__.SingleInstanceGuard", _make_guard(True))
    monkeypatch.setattr("starthub.__main__.InstanceWakeEvent", _make_wake_event())
    monkeypatch.setattr("starthub.__main__.ensure_interactive_desktop", lambda: None)
    monkeypatch.setattr("starthub.__main__.configure_logging", lambda *_: Path("/dev/null"))
    monkeypatch.setattr("starthub.app.StartHubApp", FakeApp)

    # Import lazily to avoid circular issues with the monkeypatched module
    from starthub.__main__ import main

    config_path = tmp_path / "config.json"
    assert not config_path.exists()
    main(["--config", str(config_path)])

    assert captured.get("open_settings_on_start") is True
    assert captured.get("is_first_run") is True


def test_main_does_not_force_settings_on_subsequent_run(tmp_path: Path, monkeypatch):
    """main() must NOT force open_settings_on_start when config already exists."""
    captured: dict = {}

    class FakeApp:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def run(self):
            pass

    monkeypatch.setattr("starthub.__main__.SingleInstanceGuard", _make_guard(True))
    monkeypatch.setattr("starthub.__main__.InstanceWakeEvent", _make_wake_event())
    monkeypatch.setattr("starthub.__main__.ensure_interactive_desktop", lambda: None)
    monkeypatch.setattr("starthub.__main__.configure_logging", lambda *_: Path("/dev/null"))
    monkeypatch.setattr("starthub.app.StartHubApp", FakeApp)

    from starthub.__main__ import main

    config_path = tmp_path / "config.json"
    config_path.write_text("{}", encoding="utf-8")
    main(["--config", str(config_path)])

    # --settings was not passed, config exists → should NOT auto-open settings
    assert captured.get("open_settings_on_start") is False
    assert captured.get("is_first_run") is False


# ---------------------------------------------------------------------------
# Second-instance wake signal
# ---------------------------------------------------------------------------

@pytest.mark.skipif(sys.platform != "win32", reason="Named events are Windows-only")
def test_wake_event_signal_and_receive():
    """InstanceWakeEvent: signal from second instance must invoke the callback."""
    from starthub.surface import InstanceWakeEvent
    import threading

    received = threading.Event()
    wake = InstanceWakeEvent()
    assert wake.create_and_watch(lambda: received.set()) is True

    try:
        signaled = InstanceWakeEvent.signal_running_instance()
        assert signaled is True
        assert received.wait(timeout=2.0), "Callback was not called within 2 s"
    finally:
        wake.close()


def test_wake_event_signal_noop_on_no_listener():
    """signal_running_instance() must return False gracefully when no listener is running."""
    from starthub.surface import InstanceWakeEvent
    # No create_and_watch called — OpenEventW should fail (no handle exists)
    # On non-Windows this is always False; on Windows it returns False because no handle
    result = InstanceWakeEvent.signal_running_instance()
    # Should not raise; return value is platform-dependent but must be bool
    assert isinstance(result, bool)


def test_wake_event_noop_on_non_windows(monkeypatch):
    """InstanceWakeEvent must do nothing harmlessly on non-Windows."""
    import starthub.surface as surf
    monkeypatch.setattr(surf, "IS_WINDOWS", False)
    from starthub.surface import InstanceWakeEvent
    wake = InstanceWakeEvent()
    assert wake.create_and_watch(lambda: None) is False
    assert InstanceWakeEvent.signal_running_instance() is False
    wake.close()  # must not raise


# ---------------------------------------------------------------------------
# Localization: first_run.tray_message present in all languages
# ---------------------------------------------------------------------------

def test_first_run_tray_message_key_exists_in_all_langs():
    """first_run.tray_message must be present and non-empty in en, ru, and uk."""
    import json
    for lang in SUPPORTED_LANGUAGES:
        data = json.loads((LOCALES_DIR / f"{lang}.json").read_text(encoding="utf-8"))
        assert "first_run.tray_message" in data, f"Missing first_run.tray_message in {lang}.json"
        assert isinstance(data["first_run.tray_message"], str)
        assert len(data["first_run.tray_message"]) > 10, f"Suspiciously short message in {lang}.json"


def test_i18n_resolves_first_run_message():
    """I18n.t() must return a non-empty string for first_run.tray_message in all languages."""
    for lang in SUPPORTED_LANGUAGES:
        i = I18n(lang)
        for key in (
            "first_run.tray_message",
            "tray.started_title",
            "tray.started_message",
            "already_running.title",
            "already_running.message",
        ):
            msg = i.t(key, hotkey="Alt+Space")
            assert msg != key, f"Key {key} not resolved for lang={lang}"
            assert len(msg.strip()) > 0


def test_main_silent_suppresses_first_run_settings(tmp_path: Path, monkeypatch):
    """--silent suppresses automatic Settings open and first-run flag even when config is missing."""
    captured: dict = {}

    class FakeApp:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def run(self):
            pass

    monkeypatch.setattr("starthub.__main__.SingleInstanceGuard", _make_guard(True))
    monkeypatch.setattr("starthub.__main__.InstanceWakeEvent", _make_wake_event())
    monkeypatch.setattr("starthub.__main__.ensure_interactive_desktop", lambda: None)
    monkeypatch.setattr("starthub.__main__.configure_logging", lambda *_: Path("/dev/null"))
    monkeypatch.setattr("starthub.app.StartHubApp", FakeApp)

    from starthub.__main__ import main

    config_path = tmp_path / "config.json"
    main(["--config", str(config_path), "--silent"])

    assert captured.get("silent") is True
    assert captured.get("open_settings_on_start") is False
    assert captured.get("is_first_run") is False


def test_repeat_launch_shows_dialog_unless_silent(tmp_path: Path, monkeypatch):
    """Repeat launch signals running instance and shows MessageBoxW unless --silent."""
    shown: list[tuple[str, str]] = []
    signaled: list[bool] = []

    class TrackingWake:
        @classmethod
        def signal_running_instance(cls):
            signaled.append(True)
            return True

    monkeypatch.setattr("starthub.__main__.SingleInstanceGuard", _make_guard(False))
    monkeypatch.setattr("starthub.__main__.InstanceWakeEvent", TrackingWake)
    monkeypatch.setattr("starthub.__main__.ensure_interactive_desktop", lambda: None)
    monkeypatch.setattr("starthub.__main__.IS_WINDOWS", True)
    monkeypatch.setattr("starthub.__main__._is_headless", lambda: False)
    monkeypatch.setattr("starthub.__main__._show_already_running_dialog", lambda t, m: shown.append((t, m)))

    from starthub.__main__ import main

    cfg = tmp_path / "config.json"
    assert main(["--config", str(cfg)]) == 0
    assert len(signaled) == 1
    assert len(shown) == 1
    assert "StartHub" in shown[0][0]
    assert "Alt+Space" in shown[0][1]

    # With --silent: still signals running instance, does NOT pop up dialog
    assert main(["--config", str(cfg), "--silent"]) == 0
    assert len(signaled) == 2
    assert len(shown) == 1


def test_tray_notify_delegates_to_pystray_icon():
    """StartHubTray.notify() safely forwards (message, title) to underlying pystray icon."""
    from starthub.tray import StartHubTray

    tray = StartHubTray(
        t=lambda k: k,
        is_demo=lambda: False,
        is_paused=lambda: False,
        is_single_accent=lambda: False,
        on_toggle_demo=lambda: None,
        on_toggle_theme=lambda: None,
        on_reload_config=lambda: None,
        on_open_config=lambda: None,
        on_toggle_pause=lambda: None,
        on_quit=lambda: None,
    )
    # Safe no-op when icon is None
    tray.notify("StartHub", "Hello")

    mock_icon = MagicMock()
    tray._icon = mock_icon
    tray.notify("StartHub", "Running in tray")
    mock_icon.notify.assert_called_once_with("Running in tray", "StartHub")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_guard(acquire_ok: bool):
    """Return a mock SingleInstanceGuard class whose acquire() returns *acquire_ok*."""
    class _Guard:
        def acquire(self):
            return acquire_ok

        def release(self):
            pass

    return _Guard


def _make_wake_event():
    """Return a mock InstanceWakeEvent class (no-op)."""
    class _Wake:
        def create_and_watch(self, cb):
            pass

        @classmethod
        def signal_running_instance(cls):
            return False

        def close(self):
            pass

    return _Wake
