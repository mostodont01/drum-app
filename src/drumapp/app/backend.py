"""The bridge between QML and the library: search results, playback, favourites."""
import random
from typing import ClassVar

from PySide6.QtCore import Property, QAbstractListModel, QModelIndex, QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from ..library import song_path


class SongModel(QAbstractListModel):
    ROLES: ClassVar = {Qt.UserRole + n: name.encode() for n, name in
             enumerate(["key", "title", "artist", "genre", "bpm", "length", "favourite"], 1)}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.songs, self.favourites = [], set()

    def roleNames(self):
        return self.ROLES

    def rowCount(self, parent=QModelIndex()):  # noqa: B008
        return 0 if parent.isValid() else len(self.songs)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or role not in self.ROLES:
            return None
        song, name = self.songs[index.row()], self.ROLES[role].decode()
        return song.key in self.favourites if name == "favourite" else getattr(song, name)

    def show(self, songs):
        self.beginResetModel()
        self.songs = songs
        self.endResetModel()

    def refresh(self):
        if self.songs:
            self.dataChanged.emit(self.index(0), self.index(len(self.songs) - 1))


class Backend(QObject):
    listChanged = Signal()
    songChanged = Signal()
    playingChanged = Signal()
    positionChanged = Signal()
    durationChanged = Signal()
    volumeChanged = Signal()
    message = Signal(str)

    def __init__(self, library, state, root, parent=None):
        super().__init__(parent)
        self.library, self.state, self.root = library, state, root
        self.model = SongModel(self)
        self.model.favourites = state.favourites()
        self._query, self._heading, self._song, self._tab = "", "", None, "all"
        self._queue, self._pool, self._random = [], [], False
        self.output = QAudioOutput(self)
        self.output.setVolume(float(state.get("volume", "0.8")))
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.output)
        self.player.playbackStateChanged.connect(self.playingChanged)
        self.player.mediaStatusChanged.connect(self._status)
        self.player.positionChanged.connect(self.positionChanged)
        self.player.durationChanged.connect(self.durationChanged)
        self.player.errorOccurred.connect(lambda _, text: self.message.emit(f"Can't play this song: {text}"))
        self.refresh()

    # --- the list
    @Property(QObject, constant=True)
    def songs(self):
        return self.model

    @Property(str, notify=listChanged)
    def heading(self):
        return self._heading

    @Property(str, notify=listChanged)
    def query(self):
        return self._query

    @Slot(str)
    def search(self, text):
        if text != self._query:
            self._query = text
            self.refresh()

    @Slot()
    def refresh(self):
        if self._query.strip():
            songs = self.library.search(self._query)
            self._heading = f"{len(songs)} song" + ("" if len(songs) == 1 else "s")
            if self.library.corrected:
                self._heading += f" for “{self.library.corrected}”"
        else:
            songs = getattr(self, f"_{self._tab}")()
            self._heading = f"{len(songs)} song" + ("" if len(songs) == 1 else "s")
        self.model.show(songs)
        self.listChanged.emit()

    def _all(self):
        return self.library.songs

    def _favourites(self):
        return [s for s in self.library.songs if s.key in self.model.favourites]

    def _recent(self):
        by_key = self.library.by_key
        return [by_key[k] for k in self.state.recent() if k in by_key]

    @Property(str, notify=listChanged)
    def tab(self):
        return self._tab

    @Slot(str)
    def openTab(self, name):
        """all | favourites | recent: the list shown while the search box is empty."""
        if name in ("all", "favourites", "recent"):
            self._tab, self._query = name, ""
            self.refresh()

    @Slot(str, result=int)
    def rowOfLetter(self, letter):
        """The first row of the whole library whose band starts with this letter or a later one ('#': the top)."""
        if letter == "#":
            return 0
        songs = self.library.songs
        return next((n for n, s in enumerate(songs) if s.names[0][:1] >= letter.lower()), max(len(songs) - 1, 0))

    @Slot(int, result=str)
    def letterOfRow(self, row):
        songs = self.library.songs
        letter = songs[row].names[0][:1].upper() if 0 <= row < len(songs) else ""
        return letter if "A" <= letter <= "Z" else "#"

    @Slot(str)
    def toggleFavourite(self, key):
        self.state.toggle_favourite(key)
        self.model.favourites = self.state.favourites()
        self.model.refresh()
        self.songChanged.emit()

    # --- playback
    @Slot(str)
    def play(self, key):
        """A song picked by hand: Next goes down the list it was picked from, and it stops at its end."""
        song = self.library.by_key.get(key)
        if not song or not self._start(song):
            self.message.emit("This song isn't on this device")
            return
        songs = self.model.songs
        at = next((n for n, s in enumerate(songs) if s.key == key), len(songs))
        self._queue, self._random = songs[at + 1:], False

    def _start(self, song):
        path = song_path(self.root, song.key)
        if not path:
            return False
        self._song = song
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.player.play()
        self.state.played(song.key)
        self.songChanged.emit()
        return True

    @Slot()
    def playRandom(self):
        """Random songs from the list on screen, one after another, until a song is picked by hand or closed."""
        self._pool, self._queue, self._random = list(self.model.songs), [], True
        self.next()

    @Slot()
    def next(self):
        """The next song that is on this device. Random: each song of the list once, then the list again."""
        while self._queue:
            if self._start(self._queue.pop(0)):
                return
        if self._random:
            self._queue = [s for s in self._pool if s.key != self.key]
            random.shuffle(self._queue)
            while self._queue:
                if self._start(self._queue.pop(0)):
                    return
        self.message.emit("No other song from this list is on this device")

    def _status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia and self._random:
            QTimer.singleShot(0, self._ended)  # not from inside the player's own signal

    def _ended(self):
        if self._random and self.player.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia:
            self.next()

    @Slot()
    def close(self):
        self._queue, self._random, self._song = [], False, None
        self.player.stop()
        self.player.setSource(QUrl())
        self.songChanged.emit()

    @Slot(int)
    def skip(self, seconds):
        if self._song:
            self.seek(self.position + seconds * 1000)

    @Slot()
    def toggle(self):
        if self.playing:
            self.player.pause()
        elif self._song:
            self.player.play()

    @Slot()
    def restart(self):
        self.player.setPosition(0)

    @Slot(int)
    def seek(self, ms):
        self.player.setPosition(max(0, min(ms, self.duration)))

    @Property(bool, notify=playingChanged)
    def playing(self):
        return self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    @Property(int, notify=positionChanged)
    def position(self):
        return self.player.position()

    @Property(int, notify=durationChanged)
    def duration(self):
        return self.player.duration()

    def _volume(self):
        return self.output.volume()

    def _set_volume(self, value):
        self.output.setVolume(value)
        self.state.set("volume", round(value, 3))
        self.volumeChanged.emit()

    volume = Property(float, _volume, _set_volume, notify=volumeChanged)

    @Property(str, notify=songChanged)
    def key(self):
        return self._song.key if self._song else ""

    @Property(str, notify=songChanged)
    def title(self):
        return self._song.title if self._song else ""

    @Property(str, notify=songChanged)
    def artist(self):
        return self._song.artist if self._song else ""

    @Property(int, notify=songChanged)
    def bpm(self):
        return self._song.bpm if self._song else 0

    @Property(bool, notify=songChanged)
    def favourite(self):
        return bool(self._song) and self._song.key in self.model.favourites
