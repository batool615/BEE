"""BEE's voice: cute buzzes, hums and happy trills, synthesized.

No recordings: each sound is a few pitch glides on a soft, buzzy tone (a handful of
harmonics, flickering at wing-beat speed) shaped with a gentle start and end, so
they sound like a small friendly bee rather than a test tone. Plain Python, so the
sounds can be checked without any audio device; the app plays them.
"""

from __future__ import annotations

import io
import math
import struct
import wave
from collections.abc import Sequence

RATE = 22050
"""Samples a second: plenty for sounds that stay under 5 kHz."""

Note = tuple[float, float, float]
"""Seconds, starting pitch and ending pitch (Hz); a pitch of 0 is a rest."""


def _notes(notes: Sequence[Note], *, warble: float = 0.0, flutter: float = 38.0) -> list[float]:
    """Render notes as samples in -1..1. ``warble`` adds a wobble in the pitch (Hz of
    swing); ``flutter`` is the speed (Hz) of the wing-beat flicker in the loudness."""
    out: list[float] = []
    phase = 0.0
    for seconds, start, end in notes:
        count = max(1, int(seconds * RATE))
        attack, release = int(0.012 * RATE), int(0.03 * RATE)
        for i in range(count):
            if start <= 0:
                out.append(0.0)
                continue
            t = i / count
            freq = start + (end - start) * (t * t * (3 - 2 * t))
            if warble:
                freq += warble * math.sin(2 * math.pi * 14 * i / RATE)
            phase += 2 * math.pi * freq / RATE
            tone = (
                math.sin(phase)
                + 0.5 * math.sin(2 * phase)
                + 0.3 * math.sin(3 * phase)
                + 0.15 * math.sin(4 * phase)
            )
            beat = 0.72 + 0.28 * math.sin(2 * math.pi * flutter * i / RATE)
            envelope = min(1.0, i / attack if attack else 1.0, (count - i) / release)
            out.append(tone / 1.95 * beat * envelope)
    return out


def _rest(seconds: float) -> Note:
    return (seconds, 0.0, 0.0)


def _bell(pitch: float = 2350.0, seconds: float = 0.7) -> list[float]:
    """A small brass bell: a struck tone with a bright overtone, dying away."""
    out = []
    for i in range(int(seconds * RATE)):
        t = i / RATE
        ring = math.sin(2 * math.pi * pitch * t) + 0.35 * math.sin(2 * math.pi * pitch * 2.76 * t)
        strike = min(1.0, i / (0.002 * RATE))
        out.append(ring / 1.35 * strike * math.exp(-t * 7.0))
    return out


SOUNDS: dict[str, list[float]] = {}
"""Every sound by name, rendered on first use (see :func:`sound`)."""

_RECIPES = {
    # Little contact buzzes, now and then.
    "buzz_a": lambda: _notes([(0.16, 230, 330)]),
    "buzz_b": lambda: _notes([(0.1, 300, 250), (0.12, 250, 340)]),
    "buzz_c": lambda: _notes([(0.08, 260, 340), _rest(0.06), (0.1, 270, 360)]),
    # One tune per whistle phrase, in the order of her whistle phrases.
    "whistle_0": lambda: _notes([(0.2, 260, 420), _rest(0.07), (0.22, 260, 440)]),
    "whistle_1": lambda: _notes([(0.14, 320, 400), _rest(0.04), (0.2, 360, 470)]),
    "whistle_2": lambda: _notes(
        [(0.09, 280, 280), _rest(0.06), (0.09, 280, 280), _rest(0.06), (0.34, 260, 480)]
    ),
    "whistle_3": lambda: _notes([(0.2, 340, 320), (0.26, 260, 230)]),
    "whistle_4": lambda: _notes(
        [(0.14, 300, 320), (0.14, 360, 360), _rest(0.05), (0.14, 300, 300), (0.24, 330, 420)]
    ),
    "whistle_5": lambda: _notes(
        [(0.16, 250, 255), (0.16, 315, 320), (0.22, 380, 390), (0.26, 315, 300)]
    ),
    # Asking for honey: a pleading rise, twice.
    "ask": lambda: _notes([(0.14, 280, 420), _rest(0.09), (0.18, 290, 450)]),
    # Greeting you back: a bright two-note hello.
    "greeting": lambda: _notes([(0.12, 320, 430), _rest(0.05), (0.2, 350, 500)]),
    # Content (a sip of nectar, a meal): a quick wobbly trill.
    "trill": lambda: _notes([(0.36, 360, 400)], warble=40),
    # Break time! A bright little three-note call.
    "break": lambda: _notes(
        [(0.12, 300, 310), _rest(0.03), (0.12, 360, 370), _rest(0.03), (0.26, 410, 520)]
    ),
    # Her bell, pecked: a soft ting.
    "ting": lambda: _bell(),
}
BUZZS = ("buzz_a", "buzz_b", "buzz_c")
WHISTLE_TUNES = 6


def names() -> tuple[str, ...]:
    return tuple(_RECIPES)


def sound(name: str) -> list[float]:
    if name not in SOUNDS:
        SOUNDS[name] = _RECIPES[name]()
    return SOUNDS[name]


def whistle_for(phrase: int) -> str:
    """The tune that goes with the ``phrase``-th whistle in the config."""
    return f"whistle_{phrase % WHISTLE_TUNES}"


def wav(samples: Sequence[float]) -> bytes:
    """16-bit mono WAV of ``samples`` (in -1..1)."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(
            b"".join(struct.pack("<h", round(max(-1.0, min(1.0, s)) * 32000)) for s in samples)
        )
    return buffer.getvalue()
