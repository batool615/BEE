<p align="center"><img src="docs/logo.png" alt="BEE logo" width="140"></p>

<h1 align="center">BEE</h1>

<p align="center">A cute animated pixel-art honeybee that lives on your desktop.</p>

<p align="center">
  <a href="https://github.com/batool615/BEE/actions/workflows/ci.yml"><img src="https://github.com/batool615/BEE/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/batool615/BEE/releases/latest"><img src="https://img.shields.io/github/v/release/batool615/BEE" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-yellow" alt="MIT licence"></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-blue" alt="Windows 10 and 11">
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+">
</p>

<p align="center">
  <img src="docs/bee-demo.gif" alt="BEE walking, flying, hovering, getting happy, visiting flowers, making honey and napping" width="720"><br>
  <sub>What BEE does, recorded from the real app (plain backdrop, not a desktop).</sub>
</p>

<p align="center">
  <img src="docs/screenshots/flowers.png" alt="BEE visiting a flower, hearts floating up, her hive on the right" width="720"><br>
  <sub>BEE visiting a flower, with her hive on the right. Rendered from the app itself on a plain backdrop.</sub>
</p>

A cute pixel-art honeybee that lives on your desktop. Windows 10 and 11 (Linux works too, on X11).

BEE flies, hovers, walks, naps and does a happy wiggle; follows your mouse; perches on your
windows; visits flowers that grow on your desktop, sips their nectar and turns it into honey
in her beehive. She gets hungry and tired, grows fond of you, buzzes, and leaves little hearts.
Everything is original pixel art drawn in code, and every sound is synthesized: no asset files.

> BEE is a fork of [Zengo](https://github.com/Jayousi7/zengo) by jayousi7 (MIT), re-themed
> from a cockatiel to a bee. The original copyright and licence are kept in `LICENSE`.

## Screenshots

| Hive and hearts | Settings |
| --- | --- |
| <img src="docs/screenshots/hive.png" width="480"> | <img src="docs/screenshots/settings.png" width="300"> |

## Install

- **Installer** (Windows, from the [Releases page](../../releases/latest)): `bee-1.0.1-setup.exe`. Installs for you alone (no admin rights),
  adds a Start-menu entry, an optional desktop icon and start-at-login, and an uninstaller.
- **Portable**: `bee.exe`, a single file; just run it.
- **From source**: `pip install -e .` then `bee` (or `python -m bee`). Needs Python 3.11+.

### Building BEE.exe and the installer yourself

PyInstaller cannot cross-compile, so build on Windows:

1. Install Python 3.11+ and (for the installer) [Inno Setup 6](https://jrsoftware.org/isinfo.php).
2. Run `scripts\build_windows.bat`.

It produces `dist\bee.exe` and `dist\bee-<version>-setup.exe`. The GitHub workflow in
`.github/workflows/ci.yml` does the same on a tag. On Linux, `python scripts/build.py`
builds the `bee` binary.

## Living on your desktop

- **Movement**: flying, hovering, walking, napping, a happy dance. She follows your pointer
  (turn on *Follow my mouse* in the menu or settings) and lands on the tops of your windows,
  riding along if you move one.
- **Flowers and honey**: up to four flowers (daisy, rose, cornflower) grow on the desktop.
  She flies to a ripe one, fills her nectar pouch, carries it home and turns it into jars of
  honey. Feed her a jar for a bigger boost than a drop.
- **Her hive**: a skep hangs in a corner of the screen. When she is tired she goes in to rest.
- **Needs**: *fullness*, *energy*, *happiness* and *friendship* (the bond). Petting, feeding,
  flowers and sleeping in the hive raise them; flying and time lower them. Devoted bees
  greet you when you come back; grumpy ones keep their distance. Hearts float up when she
  is pleased.
- **Sounds**: little buzzes, hums and trills. Mute or set the volume in settings.
- **Focus timer (Pomodoro)**: *Focus…* in the tray menu or the *Focus* tab. 25 minutes focus,
  5 break, long breaks, all adjustable. She settles quietly while you work and calls you at
  the break. A ring on the tray icon shows the time left.
- **Break reminders**, a **chasing game**, an optional **bath**, toys (bell, mirror) and
  **seasons** are all still here, switched in the *Life* tab.
- **Settings**: a dark, honey-yellow window with General, Life, Garden, Focus, Words and
  Sounds tabs. Changes apply at once.
- **Saved progress**: needs, garden, honey, hive and bond are saved between sessions in
  `%APPDATA%\BEE\state.json` (`~/.local/share/BEE/state.json` on Linux). *Reset BEE* in settings starts over.

Right click her for the menu: Feed, Send to / Call out of the hive, Plant a flower,
Follow my mouse, Settings, Quit.

## Command line

```
bee --scale 3        # bigger bee (overrides the size setting)
bee --fps 60
bee --quick          # short timers, for trying things out
bee --branch-now     # grow a branch straight away
bee --season winter  # show a season whatever the date
```

## Development

```
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen pytest
ruff check . && ruff format --check .
python scripts/make_icons.py     # regenerate packaging/icons from her pixel art
python scripts/make_demo.py      # re-record docs/bee-demo.gif from the real app
```

Layout: `src/bee/sprites/` (pixel art and clips), `behavior/` (state machine, needs, garden,
hive), `ui/` (Qt windows, tray, settings), `sounds.py`, `app.py`.

## Licence

MIT. Copyright (c) 2026 jayousi7 (original Zengo) and BEE contributors. See `LICENSE`.
