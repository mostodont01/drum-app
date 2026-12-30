"""The song index: read tags, store them in SQLite, search. No Qt here.

A song's key is its path below the library folder without the extension, so an index made from the FLAC
originals also fits the Opus copies on the tablet."""
import os
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import astuple, dataclass, field, fields
from difflib import get_close_matches
from pathlib import Path

AUDIO = (".opus", ".flac", ".ogg", ".mp3", ".m4a", ".wav")
SCHEMA = """CREATE TABLE IF NOT EXISTS songs (
    key TEXT PRIMARY KEY, title TEXT, artist TEXT, album TEXT, genre TEXT, bpm INTEGER, year TEXT,
    length REAL, size INTEGER, mtime INTEGER);
CREATE TABLE IF NOT EXISTS artist_genres (artist TEXT PRIMARY KEY, genre TEXT);"""


@dataclass
class Song:
    key: str
    title: str
    artist: str = ""
    album: str = ""
    genre: str = ""
    bpm: int = 0
    year: str = ""
    length: float = 0.0
    size: int = 0
    mtime: int = 0
    # filled in by Library.load, so that a search doesn't have to normalize thousands of names
    words: str = field(default="", compare=False, repr=False)
    names: tuple = field(default=(), compare=False, repr=False)


COLUMNS = [f.name for f in fields(Song) if f.name not in ("words", "names")]


def normalize(text):
    """Lower case, no accents, no apostrophes, other punctuation as spaces."""
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"['’`´]", "", text)
    return " ".join(re.sub(r"[^\w]+|_", " ", text).split())


def squash(text):
    """AC/DC -> acdc, so both spellings find it."""
    return normalize(text).replace(" ", "")


def parse_name(stem):
    """'Artist - Title' -> (artist, title)."""
    artist, sep, title = stem.partition(" - ")
    return (artist.strip(), title.strip()) if sep else ("", stem.strip())


def read_song(root, rel):
    """Read one file's tags; the file name fills in whatever they lack."""
    from mutagen import File, MutagenError

    path = Path(root, rel)
    stat = path.stat()
    artist, title = parse_name(path.stem)
    song = Song(os.path.splitext(rel)[0], title, artist, size=stat.st_size, mtime=int(stat.st_mtime))
    try:
        audio = File(path, easy=True)
    except MutagenError:
        audio = None
    if audio is None:
        return song
    tags = audio.tags or {}

    def tag(name):
        try:
            values = tags.get(name) or []
        except (KeyError, ValueError):
            return ""
        return "; ".join(str(v).strip() for v in values if str(v).strip())

    song.title = tag("title") or song.title
    song.artist = tag("artist") or song.artist
    song.album = tag("album")
    song.genre = tag("genre")
    year = re.match(r"[12]\d{3}", tag("date"))
    song.year = year.group() if year else ""
    bpm = re.match(r"\d+", tag("bpm"))
    song.bpm = int(bpm.group()) if bpm else 0
    song.length = audio.info.length if audio.info else 0.0
    return song


def find_files(root):
    """{relative path: (size, mtime)} of every audio file; .opus wins over the same song in another format."""
    found = {}

    def walk(folder, prefix):
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.name.startswith("._"):  # macOS leftovers; a plain dot is fine (".38 Special")
                    continue
                if entry.is_dir():
                    if entry.name.startswith((".", "@", "#")):  # hidden and Synology's own folders
                        continue
                    walk(entry.path, f"{prefix}{entry.name}/")
                    continue
                stem, ext = os.path.splitext(entry.name)
                if ext.lower() not in AUDIO:
                    continue
                rank = AUDIO.index(ext.lower())
                key = prefix + stem
                if key not in found or rank < found[key][0]:
                    stat = entry.stat()
                    found[key] = (rank, prefix + entry.name, stat.st_size, int(stat.st_mtime))

    walk(root, "")
    return {rel: (size, mtime) for _, rel, size, mtime in found.values()}


class Library:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.db_path)
        self.db.executescript(SCHEMA)
        self.songs = []
        self.by_key = {}
        self.corrected = ""
        self.load()

    def load(self):
        extra = dict(self.db.execute("SELECT artist, genre FROM artist_genres"))
        self.songs = [Song(*row) for row in self.db.execute(f"SELECT {', '.join(COLUMNS)} FROM songs")]
        own = defaultdict(Counter)
        for s in self.songs:
            if s.genre and s.artist:
                own[normalize(s.artist)][s.genre] += 1
        for s in self.songs:
            if not s.genre:  # the band's most common genre here, else the one looked up online
                name = normalize(s.artist)
                s.genre = own[name].most_common(1)[0][0] if name in own else extra.get(name, "")
            artist, title, genre, _ = parts = [normalize(x) for x in (s.artist, s.title, s.genre, s.album)]
            joined = [p.replace(" ", "") for p in parts]
            s.words = " ".join(["", *parts, normalize(s.key), *joined, ""])
            s.names = (artist, title, f" {genre} ", joined[0])
        self.songs.sort(key=lambda s: s.names[:2])
        self.by_key = {s.key: s for s in self.songs}
        self._vocabulary = None

    def scan(self, root, progress=None, workers=8):
        """Bring the index up to date with the folder. Returns (added or changed, removed, errors)."""
        files = find_files(root)
        if not files and self.songs:
            raise OSError(f"no songs found in {root}; keeping the old index")
        known = {k: (size, mtime) for k, size, mtime in self.db.execute("SELECT key, size, mtime FROM songs")}
        todo = [rel for rel, stat in files.items() if known.get(os.path.splitext(rel)[0]) != stat]
        gone = known.keys() - {os.path.splitext(rel)[0] for rel in files}
        errors = []

        def read(rel):
            try:
                return read_song(root, rel)
            except OSError as e:
                return f"{rel}: {e}"

        sql = f"INSERT OR REPLACE INTO songs ({', '.join(COLUMNS)}) VALUES ({', '.join('?' * len(COLUMNS))})"
        with ThreadPoolExecutor(workers) as pool:
            for n, song in enumerate(pool.map(read, todo), 1):
                if isinstance(song, str):
                    errors.append(song)
                else:
                    self.db.execute(sql, astuple(song)[:len(COLUMNS)])
                if progress:
                    progress(n, len(todo))
                if n % 200 == 0:
                    self.db.commit()
        self.db.executemany("DELETE FROM songs WHERE key = ?", [(k,) for k in gone])
        self.db.commit()
        self.load()
        return len(todo) - len(errors), len(gone), errors

    def artists_without_genre(self):
        """{normalized name: name} of artists with a song that has no genre and that weren't looked up yet."""
        done = {a for (a,) in self.db.execute("SELECT artist FROM artist_genres")}
        names = {normalize(s.artist): s.artist for s in self.songs if not s.genre and s.artist}
        return {k: v for k, v in names.items() if k and k not in done}

    def set_artist_genre(self, artist, genre):
        self.db.execute("INSERT OR REPLACE INTO artist_genres VALUES (?, ?)", (normalize(artist), genre))
        self.db.commit()

    def _correct(self, word):
        """The closest word in the library, for typos."""
        if len(word) < 4:
            return word
        if self._vocabulary is None:
            self._vocabulary = {w for s in self.songs for w in s.words.split() if len(w) > 2}
        near = [w for w in self._vocabulary if abs(len(w) - len(word)) <= 2]
        match = get_close_matches(word, near, 1, 0.75 if len(word) < 6 else 0.8)
        return match[0] if match else word

    def search(self, query):
        """Songs that contain every word of the query (artist, title, album, genre), best matches first.
        `corrected` then holds the query that was really used when a typo was fixed, else ''."""
        self.corrected = ""
        words = [w for w in map(squash, query.split()) if w]
        if not words:
            return []
        hits = self._match(words)
        if not hits:
            fixed = [w if any(w in s.words for s in self.songs) else self._correct(w) for w in words]
            if fixed != words:
                words, hits = fixed, self._match(fixed)
                self.corrected = " ".join(fixed) if hits else ""
        text, joined = " ".join(words), "".join(words)

        def rank(s):
            artist, title, genre, joined_artist = s.names
            if text in (artist, title) or joined == joined_artist:
                return 0
            if f" {text} " in genre:
                return 1
            if f" {text} " in f" {artist} ":
                return 2
            return 3 if all(f" {w}" in s.words for w in words) else 4

        return sorted(hits, key=rank)  # stable: stays alphabetical inside a rank

    def _match(self, words):
        return [s for s in self.songs if all(w in s.words for w in words)]


def song_path(root, key):
    """The song's file in the library, whatever its format; None when it isn't there."""
    for ext in AUDIO:
        path = Path(root, key + ext)
        if path.exists():
            return path
    return None


class State:
    """Favourites, recently played and the volume: kept apart from the index, so a sync never overwrites them."""

    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript("""CREATE TABLE IF NOT EXISTS favourites (key TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS recent (key TEXT PRIMARY KEY, n INTEGER);
            CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT);""")

    def favourites(self):
        return {k for (k,) in self.db.execute("SELECT key FROM favourites")}

    def toggle_favourite(self, key):
        """Returns True when the song is a favourite now."""
        removed = self.db.execute("DELETE FROM favourites WHERE key = ?", (key,)).rowcount
        if not removed:
            self.db.execute("INSERT INTO favourites VALUES (?)", (key,))
        self.db.commit()
        return not removed

    def recent(self, limit=50):
        return [k for (k,) in self.db.execute("SELECT key FROM recent ORDER BY n DESC LIMIT ?", (limit,))]

    def played(self, key):
        self.db.execute("INSERT OR REPLACE INTO recent VALUES (?, (SELECT COALESCE(MAX(n), 0) + 1 FROM recent))", (key,))
        self.db.commit()

    def get(self, name, default):
        row = self.db.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()
        return row[0] if row else default

    def set(self, name, value):
        self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (name, str(value)))
        self.db.commit()
