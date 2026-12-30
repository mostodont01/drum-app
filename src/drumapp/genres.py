"""Look up missing genres by artist on MusicBrainz (one request a second, their limit)."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from .library import normalize

URL = "https://musicbrainz.org/ws/2/artist?"
AGENT = "drumapp/0.1 (https://github.com/mostodont01/drum-app)"
NOT_GENRES = {"seen live", "american", "british", "english", "usa", "uk", "canadian", "german", "swedish", "finnish"}


def fetch(artist):
    query = urllib.parse.urlencode({"query": f'artist:"{artist.replace(chr(34), " ")}"', "fmt": "json", "limit": 5})
    request = urllib.request.Request(URL + query, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=20) as reply:
        return json.load(reply)


def pick(artist, reply):
    """The three most voted tags of the artist with exactly this name; '' when there is none."""
    for found in reply.get("artists", []):
        if normalize(found.get("name", "")) != normalize(artist):
            continue
        tags = [t for t in found.get("tags", []) if t.get("count", 0) > 0 and t["name"].lower() not in NOT_GENRES]
        if tags:
            return "; ".join(t["name"] for t in sorted(tags, key=lambda t: -t["count"])[:3])
    return ""


def patiently(get, artist, tries=6, wait=4):
    """MusicBrainz answers 503 when it is busy: wait and ask again."""
    for attempt in range(tries):
        try:
            return get(artist)
        except urllib.error.HTTPError as e:
            if e.code != 503 or attempt == tries - 1:
                raise
            time.sleep(wait * (attempt + 1))


def fill(library, progress=None, get=fetch, pause=1.1):
    """Returns (artists found, artists asked). Failed requests are tried again on the next run."""
    todo = list(library.artists_without_genre().values())
    found = 0
    for n, artist in enumerate(todo, 1):
        try:
            genre = pick(artist, patiently(get, artist))
            library.set_artist_genre(artist, genre)
            found += bool(genre)
        except (urllib.error.URLError, TimeoutError, ValueError):
            pass
        if progress:
            progress(n, len(todo))
        time.sleep(pause)
    library.load()
    return found, len(todo)
