# drumapp

Search a big library of drumless songs and play along. Made for an old tablet next to a drum kit (Debian, touch
screen, headphones by cable); the same app runs on a laptop.

- One search box: `rock`, `linkin park` or part of a title. Accents, `AC/DC` / `acdc` and small typos don't matter.
- Favourites and recently played songs when the box is empty.
- Works by touch or keyboard: type any time to search, arrows + Enter to pick, Space to pause, Esc to clear.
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
