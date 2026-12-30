# drumapp

Search a big library of drumless songs and play along. Made for an old tablet next to a drum kit (Debian, touch
screen, headphones by cable); the same app runs on a laptop.

- One search box: `rock`, `linkin park` or part of a title. Accents, `AC/DC` / `acdc` and small typos don't matter.
- The whole library as a list, with letters down the side to jump by band; favourites and recently played songs.
- A random song from whatever list is on screen: the Tab key or the button. When it ends, another one follows.
- Works by touch or keyboard: type any time to search, arrows + Enter to pick, Space to pause, left / right to skip 10 s, Ctrl+Right for the
  next song, Esc to close the song (again: clear the search).
- Plays from its own storage, so it works offline.

## Use

```sh
uv run drumapp scan "/path/to/Drumless Tracks"      # index the originals (only reads them)
uv run drumapp genres                               # optional: missing genres from MusicBrainz
uv run --extra prepare drumapp prepare "/path/to/Drumless Tracks"   # small Opus copies in ~/drum-library
uv run drumapp                                      # the app
uv run drumapp sync otos@drums.local                # songs + index to the tablet
uv run drumapp search linkin park
```

The index and favourites are in `~/.local/share/drumapp`; `DRUMAPP_LIBRARY` and `DRUMAPP_DATA` change the folders.
No songs are included.

## Develop

```sh
uv sync --all-extras
uv run pytest -n 4
uv run ruff check .
```

MIT
