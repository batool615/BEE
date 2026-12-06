"""Packaging: running from an AppImage, and the package build script."""

from bee.ui.autostart import _desktop_split, own_command
from bee.ui.menu_entry import ensure_menu_entry


def test_from_an_appimage_he_starts_the_appimage_at_login(tmp_path, monkeypatch):
    image = tmp_path / "BEE x86_64.AppImage"
    image.write_bytes(b"")
    monkeypatch.setenv("APPIMAGE", str(image))
    assert own_command() == [str(image)]
    monkeypatch.setenv("APPIMAGE", str(tmp_path / "gone.AppImage"))
    assert own_command() != [str(tmp_path / "gone.AppImage")]


def test_an_appimage_puts_him_in_the_menu_once(tmp_path):
    image = tmp_path / "apps" / "BEE.AppImage"
    image.parent.mkdir()
    image.write_bytes(b"")
    home = tmp_path / "share"
    assert ensure_menu_entry(b"png", str(image), home)
    entry = home / "applications" / "bee.desktop"
    text = entry.read_text(encoding="utf-8")
    exec_line = next(line for line in text.splitlines() if line.startswith("Exec="))
    assert _desktop_split(exec_line.removeprefix("Exec=")) == [str(image)]
    assert "Icon=bee" in text
    assert (home / "icons/hicolor/256x256/apps/bee.png").read_bytes() == b"png"
    assert not ensure_menu_entry(b"png", str(image), home)  # nothing to do the second time
    moved = tmp_path / "BEE.AppImage"
    image.rename(moved)
    assert ensure_menu_entry(b"png", str(moved), home)  # moved: the entry follows it


def test_not_from_an_appimage_the_menu_is_left_alone(tmp_path):
    assert not ensure_menu_entry(b"png", None, tmp_path)
    assert not ensure_menu_entry(b"png", "", tmp_path)
    assert not any(tmp_path.iterdir())


def test_an_entry_for_a_deleted_appimage_is_cleared_away(tmp_path):
    image = tmp_path / "BEE-0.7.0-x86_64.AppImage"
    image.write_bytes(b"")
    home = tmp_path / "share"
    ensure_menu_entry(b"png", str(image), home)
    entry = home / "applications" / "bee.desktop"
    icon = home / "icons/hicolor/256x256/apps/bee.png"
    assert not ensure_menu_entry(b"png", "", home)  # the AppImage is still there: kept
    assert entry.exists()
    image.unlink()
    assert ensure_menu_entry(b"png", "", home)  # now from the .deb: it would hide its entry
    assert not entry.exists() and not icon.exists()
    assert not ensure_menu_entry(b"png", "", home)


def test_an_entry_he_didnt_write_for_an_appimage_is_left_alone(tmp_path):
    entry = tmp_path / "applications" / "bee.desktop"
    entry.parent.mkdir(parents=True)
    entry.write_text("[Desktop Entry]\nExec=/gone/bee --scale 3\n", encoding="utf-8")
    assert not ensure_menu_entry(b"png", "", tmp_path)
    assert entry.exists()
