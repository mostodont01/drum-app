"""drumapp scan | search | genres | prepare | sync | gui"""
import argparse
import subprocess
import sys

from . import __version__, config


def show_progress(label):
    last = -1

    def show(n, total):
        nonlocal last
        percent = 100 * n // max(total, 1)
        if percent != last:
            last = percent
            print(f"{label} {percent}% ({n}/{total})", flush=True)
    return show


def build_parser():
    p = argparse.ArgumentParser(prog="drumapp", description="Search drumless songs and play along.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command")
    c = sub.add_parser("scan", help="index a folder of songs (only reads it)")
    c.add_argument("folder", nargs="?", default=str(config.library_dir()))
    c = sub.add_parser("search", help="search the index")
    c.add_argument("query", nargs="+")
    c.add_argument("-n", type=int, default=20, help="how many results to print")
    sub.add_parser("genres", help="look up missing genres on MusicBrainz")
    c = sub.add_parser("prepare", help="make small Opus copies of a folder of songs")
    c.add_argument("source")
    c.add_argument("--bitrate", default="112k")
    c.add_argument("--workers", type=int, default=4)
    c = sub.add_parser("sync", help="copy the prepared songs and the index to the tablet")
    c.add_argument("host", nargs="?", default="otos@drums.local")
    c = sub.add_parser("gui", help="open the app (default)")
    c.add_argument("--fullscreen", action="store_true")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command in (None, "gui"):
        from .app import main as gui
        return gui.run(getattr(args, "fullscreen", False))
    if args.command == "sync":
        from .prepare import sync_commands
        for command in sync_commands(config.library_dir(), config.index_path(), args.host):
            code = subprocess.call(command)
            if code:
                return code
        return 0
    if args.command == "prepare":
        from .prepare import prepare
        made, errors = prepare(args.source, config.library_dir(), args.bitrate, args.workers, show_progress("prepare"))
        print(f"{made} songs prepared in {config.library_dir()}, {len(errors)} failed")
        print(*errors, sep="\n", file=sys.stderr, end="\n" if errors else "")
        return 1 if errors else 0

    from .library import Library
    library = Library(config.index_path())
    if args.command == "scan":
        try:
            changed, removed, errors = library.scan(args.folder, show_progress("scan"))
        except OSError as e:
            print(f"drumapp: {e}", file=sys.stderr)
            return 1
        print(f"{len(library.songs)} songs ({changed} new or changed, {removed} removed, {len(errors)} failed)")
        print(*errors, sep="\n", file=sys.stderr, end="\n" if errors else "")
        return 1 if errors else 0
    if args.command == "genres":
        from .genres import fill
        found, asked = fill(library, show_progress("genres"))
        print(f"genres found for {found} of {asked} artists")
        return 0
    hits = library.search(" ".join(args.query))
    for s in hits[:args.n]:
        print(f"{s.artist} - {s.title}" + (f"  [{s.genre}]" if s.genre else ""))
    print(f"{len(hits)} songs")
    return 0 if hits else 1
