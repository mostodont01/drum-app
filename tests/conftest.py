import math
import os
import struct
import subprocess
import wave

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SONGS = [("AC/DC", "Back in Black", "hard rock", 94), ("Linkin Park", "Numb", "alternative rock", 110),
         ("Linkin Park", "Faint", "", 135), ("Beyoncé", "Halo", "pop", 80), ("Queen", "We Will Rock You", "classic", 81),
         ("Los Lobos", "¿De qué Sirve", "latin", 100), ("Slayer", "Raining Blood", "thrash metal", 170)]


@pytest.fixture(scope="session")
def originals(tmp_path_factory):
    """A small library of tagged FLACs like the real one."""
    from mutagen.flac import FLAC

    from drumapp.prepare import ffmpeg
    root = tmp_path_factory.mktemp("originals")
    wav = root / "tone.wav"
    with wave.open(str(wav), "wb") as w:
        w.setparams((2, 2, 44100, 0, "NONE", ""))
        for i in range(44100 * 2):
            w.writeframesraw(struct.pack("<hh", *[int(4000 * math.sin(i / 20))] * 2))
    for artist, title, genre, bpm in SONGS:
        path = root / f"{artist.replace('/', '')} - {title}.flac"
        subprocess.run([ffmpeg(), "-v", "error", "-i", str(wav), str(path)], check=True)
        audio = FLAC(path)
        audio.update({"artist": artist, "title": title, "genre": genre, "bpm": str(bpm), "date": "1999-01-01"})
        audio.save()
    wav.unlink()
    (root / "cover.1.jpg").write_bytes(b"x")
    return root


@pytest.fixture
def library(originals, tmp_path):
    from drumapp.library import Library
    lib = Library(tmp_path / "data" / "index.db")
    lib.scan(originals)
    return lib
