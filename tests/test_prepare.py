import shutil
import urllib.error

import pytest

from drumapp import cli, genres, prepare


def test_prepare_makes_copies_once(originals, tmp_path):
    before = {p.name: p.stat().st_mtime_ns for p in originals.iterdir()}
    assert prepare.prepare(originals, tmp_path / "out") == (7, [])
    assert len(list((tmp_path / "out").glob("*.opus"))) == 7
    assert prepare.prepare(originals, tmp_path / "out") == (0, [])
    assert {p.name: p.stat().st_mtime_ns for p in originals.iterdir()} == before


def test_damaged_song_is_reported_and_leaves_nothing(originals, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    good = originals / "Linkin Park - Numb.flac"
    shutil.copy(good, src / "good.flac")
    data = bytearray(good.read_bytes())
    data[len(data) // 2:] = bytes(len(data) - len(data) // 2)
    (src / "bad.flac").write_bytes(data)
    made, errors = prepare.prepare(src, tmp_path / "out")
    assert made == 1 and errors[0].startswith("bad.flac")
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["good.opus"]


def test_fetch_retries(tmp_path, monkeypatch):
    src = tmp_path / "a"
    src.write_bytes(b"x" * 10)
    real, calls = open, []

    def flaky(path, mode="r"):
        calls.append(path)
        if len(calls) == 1:
            raise OSError("Invalid argument")
        return real(path, mode)
    monkeypatch.setattr(prepare, "open", flaky, raising=False)
    prepare.fetch(src, tmp_path / "b", wait=0)
    assert (tmp_path / "b").read_bytes() == b"x" * 10


def test_same_folder_refused(tmp_path):
    with pytest.raises(ValueError):
        prepare.prepare(tmp_path, tmp_path)


def test_sync_never_deletes_and_leaves_state_alone(tmp_path):
    songs, index = prepare.sync_commands("/lib", "/d/index.db", "otos@drums.local")
    assert songs[-2:] == ["/lib/", "otos@drums.local:drum-library/"]
    assert "--delete" not in songs and index[-1].endswith("index.db")


def test_genres_retry_when_busy():
    calls = []

    def busy(artist):
        calls.append(artist)
        if len(calls) < 3:
            raise urllib.error.HTTPError("", 503, "busy", {}, None)
        return {}
    assert genres.patiently(busy, "x", wait=0) == {}


def test_a_band_shares_its_genre(library):
    assert library.by_key["Linkin Park - Faint"].genre == "alternative rock"
    assert library.artists_without_genre() == {}


def test_genres_fill_only_the_gaps(library):
    library.db.execute("UPDATE songs SET genre = '' WHERE artist = 'Linkin Park'")
    library.load()
    asked = []

    def get(artist):
        asked.append(artist)
        return {"artists": [{"name": "Linkin Park Tribute", "tags": [{"name": "x", "count": 9}]},
                            {"name": "Linkin Park", "tags": [{"name": "american", "count": 9}, {"name": "nu metal", "count": 5}]}]}
    assert genres.fill(library, get=get, pause=0) == (1, 1)
    assert asked == ["Linkin Park"]
    assert {s.title for s in library.search("nu metal")} == {"Faint", "Numb"}
    assert genres.fill(library, get=get, pause=0) == (0, 0)


def test_cli(originals, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DRUMAPP_DATA", str(tmp_path))
    assert cli.main(["scan", str(originals)]) == 0
    assert cli.main(["search", "linkin", "park"]) == 0
    assert "Linkin Park - Numb  [alternative rock]" in capsys.readouterr().out
    assert cli.main(["search", "nothinglikethis"]) == 1
