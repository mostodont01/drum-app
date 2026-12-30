from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, QPoint, QPointF, Qt
from PySide6.QtTest import QTest

from drumapp.app.backend import Backend
from drumapp.app.main import create_engine
from drumapp.library import Song, State


@pytest.fixture
def backend(qapp, library, originals, tmp_path):
    b = Backend(library, State(tmp_path / "state.db"), originals)
    b.output.setMuted(True)
    yield b
    b.player.stop()


@pytest.fixture
def window(qtbot, backend):
    warnings = []
    engine = create_engine(backend)
    engine.warnings.connect(lambda w: warnings.extend(x.toString() for x in w))
    win = engine.rootObjects()[0]
    qtbot.waitUntil(win.isExposed)
    yield win
    win.close()
    engine.deleteLater()
    assert not warnings


def find(item, name):
    """Also finds items made by a Repeater, which findChild doesn't."""
    if item.objectName() == name and item.isVisible():
        return item
    return next((hit for child in item.childItems() if (hit := find(child, name))), None)


def click(window, name):
    item = find(window.contentItem(), name)
    centre = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
    QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(int(centre.x()), int(centre.y())))


def titles(backend):
    return {s.title for s in backend.model.songs}


def test_type_search_and_play(qtbot, window, backend):
    assert backend.heading == "7 songs"
    for letter in "linkin numb":
        QTest.keyClick(window, letter)
    assert titles(backend) == {"Numb"} and backend.heading == "1 song"
    QTest.keyClick(window, Qt.Key_Return)
    assert backend.title == "Numb"
    qtbot.waitUntil(lambda: backend.duration > 1900, timeout=5000)
    assert window.findChild(QObject, "nowPlaying").property("text") == "Numb"


def test_keyboard_only(qtbot, window, backend):
    for letter in "linkin":
        QTest.keyClick(window, letter)
    QTest.keyClick(window, Qt.Key_Down)
    QTest.keyClick(window, Qt.Key_Down)
    QTest.keyClick(window, Qt.Key_Return)
    assert backend.title == "Numb"
    qtbot.waitUntil(lambda: backend.playing, timeout=5000)
    QTest.keyClick(window, Qt.Key_Space)
    assert not backend.playing and backend.query == "linkin"
    for letter in "halo":  # typing starts a new search
        QTest.keyClick(window, letter)
    assert backend.query == "halo" and titles(backend) == {"Halo"}


def test_playing_pausing_and_the_end(qtbot, window, backend):
    backend.play("Beyoncé - Halo")
    qtbot.waitUntil(lambda: backend.playing, timeout=5000)
    qtbot.wait(100)
    click(window, "playPause")
    assert not backend.playing
    click(window, "playPause")
    assert backend.playing
    qtbot.waitUntil(lambda: not backend.playing, timeout=8000)
    backend.toggle()  # plays again after the end
    qtbot.waitUntil(lambda: backend.playing, timeout=5000)


def test_tabs(qtbot, window, backend):
    backend.play("Beyoncé - Halo")
    backend.toggleFavourite("Linkin Park - Faint")
    for letter in "queen":
        QTest.keyClick(window, letter)
    click(window, "tab_favourites")
    assert titles(backend) == {"Faint"} and backend.query == "" and window.findChild(QObject, "searchBox").property("text") == ""
    click(window, "tab_recent")
    assert titles(backend) == {"Halo"}
    click(window, "tab_all")
    assert len(titles(backend)) == 7 and backend.heading == "7 songs"


def test_random_key_plays_something_from_the_list(window, backend):
    for letter in "linkin":
        QTest.keyClick(window, letter)
    played = []
    for _ in range(4):
        QTest.keyClick(window, Qt.Key_Tab)
        played.append(backend.title)
    assert played in (["Faint", "Numb"] * 2, ["Numb", "Faint"] * 2)  # never the same one twice in a row
    assert backend.query == "linkin"


def test_random_skips_songs_that_are_not_here(backend, originals, tmp_path):
    (tmp_path / "songs").mkdir()
    (tmp_path / "songs" / "Beyoncé - Halo.flac").write_bytes((originals / "Beyoncé - Halo.flac").read_bytes())
    backend.root = tmp_path / "songs"
    backend.playRandom()
    assert backend.title == "Halo"


def test_random_goes_on_until_closed(qtbot, window, backend):
    for letter in "linkin":
        QTest.keyClick(window, letter)
    QTest.keyClick(window, Qt.Key_Tab)
    first = backend.title
    qtbot.waitUntil(lambda: backend.title != first, timeout=8000)  # the end of the song starts the other one
    assert {first, backend.title} == {"Faint", "Numb"}
    click(window, "next")
    assert backend.title == first
    QTest.keyClick(window, Qt.Key_Escape)
    assert backend.key == "" and not backend.playing and backend.query == "linkin"
    QTest.keyClick(window, Qt.Key_Escape)
    assert backend.query == ""


def test_next_follows_the_list(window, backend):
    songs = backend.model.songs
    backend.play(songs[0].key)
    click(window, "next")
    assert backend.key == songs[1].key
    click(window, "close")
    assert backend.key == ""


def test_space_and_arrows_with_the_search_box_focused(qtbot, window, backend):
    backend.play("Beyoncé - Halo")
    qtbot.waitUntil(lambda: backend.playing and backend.duration > 0, timeout=5000)
    skipped = []
    backend.seek = skipped.append
    QTest.keyClick(window, Qt.Key_Right)
    QTest.keyClick(window, Qt.Key_Left)
    assert skipped[0] >= 10000 and skipped[1] < 0
    QTest.keyClick(window, Qt.Key_Space)
    assert not backend.playing and backend.query == ""
    for letter in "a b":  # a search being typed keeps its spaces
        QTest.keyClick(window, letter)
    assert backend.query == "a b" and not backend.playing


def test_letter_strip_scrolls(qtbot, tmp_path, qapp):
    songs = [Song(key=f"{c}{n} - x", title="x", artist=f"{c}{n}", names=(f"{c}{n}".lower(),)) for c in "ABCDEFGHIJ" for n in range(10)]
    library = SimpleNamespace(corrected="", songs=songs, by_key={s.key: s for s in songs})
    backend = Backend(library, State(tmp_path / "many.db"), tmp_path)
    engine = create_engine(backend)
    win = engine.rootObjects()[0]
    qtbot.waitUntil(win.isExposed)
    songs, strip = win.findChild(QObject, "songList"), win.findChild(QObject, "letters")

    def spot(letter):
        at = strip.mapToScene(QPointF(strip.width() / 2, strip.height() * (" ABCDEFGHIJ".index(letter) + 0.5) / 27))
        return QPoint(int(at.x()), int(at.y()))

    QTest.mousePress(win, Qt.LeftButton, Qt.NoModifier, spot("C"))
    assert songs.property("contentY") == 20 * 76
    QTest.mouseMove(win, spot("E"))
    qtbot.waitUntil(lambda: songs.property("contentY") == 40 * 76)
    QTest.mouseRelease(win, Qt.LeftButton, Qt.NoModifier, spot("E"))
    assert strip.property("at") == "E"
    win.close()
    engine.deleteLater()


def test_letters(backend):
    artists = [s.artist for s in backend.library.songs]
    assert artists[backend.rowOfLetter("#")] == "AC/DC"
    assert artists[backend.rowOfLetter("L")] == "Linkin Park"
    assert artists[backend.rowOfLetter("M")] == "Queen"
    assert backend.rowOfLetter("Z") == 6


def test_missing_song_shows_a_message(qtbot, backend, tmp_path):
    backend.root = tmp_path
    with qtbot.waitSignal(backend.message):
        backend.play("Beyoncé - Halo")
    assert backend.key == ""


def test_volume_is_remembered(backend):
    backend.volume = 0.3
    assert float(backend.state.get("volume", "1")) == 0.3
