"""His buzzs, whistles and trills."""

import io
import wave
from dataclasses import replace
from pathlib import Path

from bee import sounds
from bee.behavior.machine import Brain
from bee.behavior.states import Fly, Idle
from bee.sounds import BUZZS

DT = 1 / 30


def test_every_sound_is_short_soft_and_a_real_wav():
    for name in sounds.names():
        samples = sounds.sound(name)
        assert 0.05 < len(samples) / sounds.RATE < 1.0  # short
        assert max(abs(s) for s in samples) <= 1.0
        with wave.open(io.BytesIO(sounds.wav(samples))) as w:
            assert (w.getnchannels(), w.getframerate()) == (1, sounds.RATE)


def test_each_whistle_phrase_has_its_own_tune(ctx):
    tunes = {sounds.whistle_for(i) for i in range(len(ctx.voice.lines("whistle")))}
    assert len(tunes) == len(ctx.voice.lines("whistle"))
    assert all(t in sounds.names() for t in tunes)


def test_a_whistle_plays_its_tune(ctx):
    brain = Brain(ctx, Idle())
    brain.double_click()
    phrase = ctx.voice.lines("whistle").index(ctx.speech.text)
    assert ctx.sounds == [sounds.whistle_for(phrase)]


def test_sipping_nectar_trills(ctx):
    from bee.behavior.garden import Flower
    from bee.behavior.states import Gather

    flower = Flower(ctx.body.x, ctx.area().bottom, grown=1.0)
    ctx.garden.flowers.append(flower)
    brain = Brain(ctx, Gather(flower))
    for _ in range(round(3 / DT)):
        brain.tick(DT)
    assert "trill" in ctx.sounds


def test_pottering_about_he_buzzs_now_and_then_but_not_mid_flight(ctx):
    ctx.config = replace(ctx.config, buzz_every=2.0)
    brain = Brain(ctx, Idle())
    for _ in range(round(10 / DT)):
        brain.tick(DT)
        if isinstance(brain.state, Fly):
            brain.transition(Idle())
    assert any(s in BUZZS for s in ctx.sounds)
    ctx.sounds.clear()
    brain.transition(Fly.tour(ctx))
    for _ in range(round(5 / DT)):
        brain.tick(DT)
    assert not any(s in BUZZS for s in ctx.sounds)


def test_the_player_makes_its_files_and_tidies_them_away():
    from bee.ui.sound import SoundPlayer

    player = SoundPlayer(0.35)
    folder = player._folder
    if folder is None:  # no Qt multimedia on this machine: quiet, and that's all
        player.play("buzz_a")
        player.close()
        return
    assert len(list(folder.glob("*.wav"))) == len(sounds.names())
    player.play("no such sound")  # ignored
    player.close()
    assert not folder.exists()


def test_without_multimedia_he_stays_quiet(monkeypatch):
    import builtins

    from bee.ui.sound import SoundPlayer

    real_import = builtins.__import__

    def no_multimedia(name, *args, **kwargs):
        if name == "PySide6.QtMultimedia":
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_multimedia)
    player = SoundPlayer(0.35)
    assert player._folder is None
    player.play("buzz_a")  # nothing happens, nothing breaks
    player.close()


def test_a_replaced_sound_plays_your_file_and_a_missing_one_his_own(tmp_path, capsys):
    from bee.ui.sound import SoundPlayer

    mine = tmp_path / "mine.wav"
    mine.write_bytes(sounds.wav(sounds.sound("buzz_a")))
    player = SoundPlayer(0.35, {"trill": mine, "ask": tmp_path / "gone.wav"})
    if player._folder is None:
        return  # no Qt multimedia here
    try:
        assert Path(player._effects["trill"].source().toLocalFile()) == mine
        assert player._effects["ask"].source().toLocalFile().endswith("ask.wav")
        assert "gone.wav" in capsys.readouterr().err
    finally:
        player.close()


def test_his_sounds_are_short_and_high():
    """Nothing harsh: no squawk, and every sound over in under a second."""
    assert "squawk" not in sounds.names()
    for name in sounds.names():
        assert len(sounds.sound(name)) / sounds.RATE < 1.0, name
