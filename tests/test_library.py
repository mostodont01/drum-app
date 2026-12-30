import shutil

import pytest

from drumapp.library import Library, State, find_files, normalize, parse_name, song_path


def names(songs):
    return [s.title for s in songs]


def test_scan_reads_tags(library):
    assert len(library.songs) == 7
    s = library.by_key["ACDC - Back in Black"]
    assert (s.artist, s.genre, s.bpm, s.year) == ("AC/DC", "hard rock", 94, "1999")
    assert 1.9 < s.length < 2.1


@pytest.mark.parametrize("query, expected", [
    ("linkin park", {"Faint", "Numb"}), ("LINKIN numb", {"Numb"}), ("acdc", {"Back in Black"}), ("ac/dc", {"Back in Black"}),
    ("beyonce", {"Halo"}), ("de que", {"¿De qué Sirve"}), ("linkn prak", {"Faint", "Numb"}), ("slayr", {"Raining Blood"}),
    ("metal", {"Raining Blood"}), ("rain", {"Raining Blood"}), ("zzzzzz", set()), ("  ", set()), ("!!", set())])
def test_search(library, query, expected):
    assert set(names(library.search(query))) == expected


def test_corrections_are_careful_and_visible(library):
    assert library.search("beyond") == []
    library.search("slayr")
    assert library.corrected == "slayer"
    library.search("slayer")
    assert library.corrected == ""


def test_genre_comes_before_title(library):
    found = names(library.search("rock"))
    assert set(found) == {"Back in Black", "Faint", "Numb", "We Will Rock You"} and found[-1] == "We Will Rock You"


def test_rescan_updates_and_removes(originals, tmp_path):
    root = tmp_path / "copy"
    shutil.copytree(originals, root)
    lib = Library(tmp_path / "i.db")
    assert lib.scan(root)[0] == 7
    assert lib.scan(root) == (0, 0, [])
    (root / "Queen - We Will Rock You.flac").unlink()
    assert lib.scan(root) == (0, 1, [])
    assert "Queen - We Will Rock You" not in lib.by_key


def test_empty_folder_keeps_the_index(library, tmp_path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(OSError):
        library.scan(tmp_path / "empty")
    assert len(library.songs) == 7


def test_untagged_or_broken_file_uses_its_name(tmp_path):
    (tmp_path / "songs").mkdir()
    (tmp_path / "songs" / "Band - A - B.flac").write_bytes(b"not a flac")
    lib = Library(tmp_path / "i.db")
    lib.scan(tmp_path / "songs")
    assert (lib.songs[0].artist, lib.songs[0].title) == ("Band", "A - B")


def test_names():
    assert parse_name("GHWT Medley") == ("", "GHWT Medley")
    assert normalize("Don't  Stop—Größe") == "dont stop grosse"


def test_song_path_prefers_opus(tmp_path):
    assert song_path(tmp_path, "a.b") is None
    (tmp_path / "a.b.flac").touch()
    assert song_path(tmp_path, "a.b").suffix == ".flac"
    (tmp_path / "a.b.opus").touch()
    assert song_path(tmp_path, "a.b").suffix == ".opus"


def test_state(tmp_path):
    st = State(tmp_path / "s.db")
    assert st.toggle_favourite("a") and st.favourites() == {"a"}
    assert not st.toggle_favourite("a")
    for k in "aba":
        st.played(k)
    assert st.recent() == ["a", "b"]
    st.set("volume", 0.5)
    assert State(tmp_path / "s.db").get("volume", "1") == "0.5"


def test_names_starting_with_a_dot(tmp_path):
    for name in (".38 Special - Hold On Loosely.flac", "._junk.flac", "a.opus.part"):
        (tmp_path / name).touch()
    (tmp_path / "@eaDir").mkdir()
    (tmp_path / "@eaDir" / "x.flac").touch()
    assert list(find_files(tmp_path)) == [".38 Special - Hold On Loosely.flac"]
